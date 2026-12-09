from dataclasses import dataclass
from typing import Any


class ProviderUnavailableError(RuntimeError):
    def __init__(self, provider: str, message: str, status_code: int = 503):
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code


@dataclass(frozen=True)
class ProviderStatus:
    name: str
    mode: str
    configured: bool
    available: bool
    capabilities: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "mode": self.mode,
            "configured": self.configured,
            "available": self.available,
            "capabilities": list(self.capabilities),
        }
