
import os
from dataclasses import dataclass
from typing import Any, Callable, Mapping


class ChannelError(Exception):
    """Permanent, human-fixable problem (missing secret, bad settings). Not retried."""


@dataclass(frozen=True)
class PublishResult:
    external_url: str | None = None


Publisher = Callable[[Mapping[str, Any], Mapping[str, Any]], PublishResult]


def secret(channel: Mapping[str, Any], name: str) -> str:
    ref = channel.get("secret_ref")
    if not ref:
        raise ChannelError(f"channel '{channel.get('name')}' has no secret_ref")
    value = os.environ.get(f"{ref}_{name}")
    if not value:
        raise ChannelError(f"missing env var {ref}_{name}")
    return value


def setting(channel: Mapping[str, Any], name: str, default: Any = None) -> Any:
    value = (channel.get("settings") or {}).get(name, default)
    if value is None:
        raise ChannelError(f"channel '{channel.get('name')}' needs settings.{name}")
    return value