"""Async HTTP client with retries, rate limiting, and sane defaults."""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass
from types import TracebackType
from typing import Any

import aiohttp

from recon_forge.config import HttpConfig

log = logging.getLogger(__name__)

_TRANSIENT_STATUSES = {408, 425, 429, 500, 502, 503, 504}


@dataclass(slots=True)
class HttpResponse:
    url: str
    status: int
    headers: dict[str, str]
    body: bytes
    elapsed: float
    final_url: str

    def text(self, encoding: str = "utf-8", errors: str = "replace") -> str:
        return self.body.decode(encoding, errors=errors)


class AsyncHttpClient:
    """Thin wrapper around :class:`aiohttp.ClientSession` with retry + concurrency control."""

    def __init__(self, config: HttpConfig | None = None) -> None:
        self.config = config or HttpConfig()
        self._semaphore = asyncio.Semaphore(self.config.concurrency)
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> AsyncHttpClient:
        connector = aiohttp.TCPConnector(
            ssl=self.config.verify_tls,
            limit=self.config.concurrency * 2,
            limit_per_host=self.config.concurrency,
            ttl_dns_cache=300,
        )
        timeout = aiohttp.ClientTimeout(total=self.config.timeout)
        self._session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={"User-Agent": self.config.user_agent},
        )
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    @property
    def session(self) -> aiohttp.ClientSession:
        if self._session is None:
            raise RuntimeError("AsyncHttpClient used outside of `async with` block")
        return self._session

    async def request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        data: Any = None,
        json_body: Any = None,
        allow_redirects: bool | None = None,
    ) -> HttpResponse:
        redirects = self.config.follow_redirects if allow_redirects is None else allow_redirects
        attempt = 0
        last_exc: Exception | None = None
        while attempt <= self.config.max_retries:
            attempt += 1
            try:
                async with self._semaphore:
                    loop = asyncio.get_running_loop()
                    start = loop.time()
                    async with self.session.request(
                        method,
                        url,
                        params=params,
                        headers=headers,
                        data=data,
                        json=json_body,
                        allow_redirects=redirects,
                    ) as resp:
                        body = await resp.read()
                        elapsed = loop.time() - start
                        if (
                            resp.status in _TRANSIENT_STATUSES
                            and attempt <= self.config.max_retries
                        ):
                            raise aiohttp.ClientResponseError(
                                resp.request_info,
                                resp.history,
                                status=resp.status,
                                message=f"Transient HTTP {resp.status}",
                                headers=resp.headers,
                            )
                        return HttpResponse(
                            url=url,
                            status=resp.status,
                            headers=dict(resp.headers),
                            body=body,
                            elapsed=elapsed,
                            final_url=str(resp.url),
                        )
            except (TimeoutError, aiohttp.ClientError, ConnectionError) as exc:
                last_exc = exc
                if attempt > self.config.max_retries:
                    break
                sleep_for = self.config.retry_backoff * (2 ** (attempt - 1))
                sleep_for += random.uniform(0, self.config.retry_backoff)
                log.debug(
                    "HTTP %s %s failed (%s) — retry %d/%d in %.2fs",
                    method,
                    url,
                    exc,
                    attempt,
                    self.config.max_retries,
                    sleep_for,
                )
                await asyncio.sleep(sleep_for)
        assert last_exc is not None
        raise last_exc

    async def get(self, url: str, **kw: Any) -> HttpResponse:
        return await self.request("GET", url, **kw)

    async def post(self, url: str, **kw: Any) -> HttpResponse:
        return await self.request("POST", url, **kw)

    async def head(self, url: str, **kw: Any) -> HttpResponse:
        kw.setdefault("allow_redirects", False)
        return await self.request("HEAD", url, **kw)
