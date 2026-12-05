"""Fail-closed configuration until external providers and budgets are implemented."""

from dataclasses import dataclass
from collections.abc import Mapping


@dataclass(frozen=True)
class Settings:
    mode: str = "offline"
    external_request_limit: int = 0
    external_token_limit: int = 0

    def __post_init__(self) -> None:
        if self.mode != "offline":
            raise ValueError("External providers are not implemented; use offline mode")
        for value in (self.external_request_limit, self.external_token_limit):
            if type(value) is not int or value != 0:
                raise ValueError("External request and token limits must remain zero")

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "Settings":
        return cls(
            mode=env.get("VOICEGUARD_MODE", "offline"),
            external_request_limit=int(env.get("VOICEGUARD_EXTERNAL_REQUEST_LIMIT", "0")),
            external_token_limit=int(env.get("VOICEGUARD_EXTERNAL_TOKEN_LIMIT", "0")),
        )

