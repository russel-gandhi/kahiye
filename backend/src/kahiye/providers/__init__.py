"""Adapters for the outside services Kahiye depends on (Sarvam, Bhashini)."""


class KeyNotSet(RuntimeError):
    """A feature was used without its API key. Shown to users as "key not set", never a crash."""

    def __init__(self, service: str):
        super().__init__(f"{service} key not set")
        self.service = service


class ProviderError(RuntimeError):
    """The service answered, but not with something we can use."""
