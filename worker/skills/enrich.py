import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ..limits import DEFAULT_HASHTAGS
from .base import Draft, Skill


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def with_utm(url: str, source: str, campaign: str, medium: str = "social") -> str:
    parts = urlsplit(url)
    q = dict(parse_qsl(parts.query))
    q.update(utm_source=source, utm_medium=medium, utm_campaign=campaign)
    return urlunsplit(parts._replace(query=urlencode(q)))


def utm_link(d: Draft, cfg) -> Draft:
    url = d.app.get("url") or ""
    if not url:
        return d
    campaign = _slug(d.campaign.get("name") or d.app.get("slug") or "launch")
    return d.with_(link=with_utm(url, d.kind or "unknown", campaign, cfg.get("medium", "social")))


def _hashtag(tag: str) -> str:
    return "".join(w[:1].upper() + w[1:] for w in re.split(r"[^A-Za-z0-9]+", tag) if w)


def hashtags(d: Draft, cfg) -> Draft:
    n = int(cfg.get("max", DEFAULT_HASHTAGS.get(d.kind, 0)))
    tags = [t for t in (_hashtag(t) for t in d.app.get("tags") or []) if t][:n]
    if d.kind == "devto":  # Dev.to tags are metadata: lowercase alphanumeric, max 4
        return d.note(tags=[t.lower() for t in tags][:4])
    return d.with_(hashtags=tuple(tags))


SKILLS = [
    Skill("utm_link", "UTM link", "enrich", "Adds the app link with per-channel UTM tags.", utm_link,
          {"medium": "string, default social"}),
    Skill("hashtags", "Hashtags", "enrich", "Turns app tags into a small number of hashtags.", hashtags,
          {"max": "int, defaults per channel"}),
]
