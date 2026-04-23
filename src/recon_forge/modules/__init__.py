"""Built-in recon modules.

Importing this package registers every built-in module with the default
:class:`~recon_forge.core.factory.ModuleFactory` so the engine can instantiate
them by name.
"""

from __future__ import annotations

from recon_forge.modules.crawler_module import CrawlerModule
from recon_forge.modules.dns_module import DnsModule
from recon_forge.modules.fingerprint_module import FingerprintModule
from recon_forge.modules.subdomain_discovery import SubdomainDiscoveryModule
from recon_forge.modules.validation_module import ValidationModule
from recon_forge.modules.whois_module import WhoisModule

__all__ = [
    "CrawlerModule",
    "DnsModule",
    "FingerprintModule",
    "SubdomainDiscoveryModule",
    "ValidationModule",
    "WhoisModule",
]
