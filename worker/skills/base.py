"""Skills are pure functions: (Draft, config) -> Draft. A bot is an ordered list of them."""
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Callable, Mapping


@dataclass(frozen=True)
class Draft:
    app: Mapping[str, Any]
    bot: Mapping[str, Any]
    channel: Mapping[str, Any]
    campaign: Mapping[str, Any]
    angle: str = ""
    title: str | None = None
    body: str = ""
    link: str = ""
    hashtags: tuple[str, ...] = ()
    footer: str = ""
    not_before: datetime | None = None
    skip_reason: str | None = None
    meta: Mapping[str, Any] = field(default_factory=dict)

    def with_(self, **changes) -> "Draft":
        return replace(self, **changes)

    def note(self, **meta) -> "Draft":
        return replace(self, meta={**self.meta, **meta})

    @property
    def kind(self) -> str:
        return self.channel.get("kind", "")


SkillFn = Callable[[Draft, Mapping[str, Any]], Draft]


@dataclass(frozen=True)
class Skill:
    key: str
    name: str
    kind: str  # compose | enrich | format | guard
    description: str
    fn: SkillFn
    config_schema: Mapping[str, Any] = field(default_factory=dict)
    version: str = "1"


def render(d: Draft) -> str:
    """Final text: body, link, hashtags, footer. Dev.to articles carry the link inside the body."""
    if d.kind == "devto":
        return d.body
    tags = " ".join(f"#{t}" for t in d.hashtags)
    parts = [d.body.strip(), d.link, tags, d.footer]
    return "\n\n".join(p for p in parts if p)
