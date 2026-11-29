from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .base import Draft, Skill


def require_link(d: Draft, cfg) -> Draft:
    has_link = d.link or (d.kind == "devto" and "http" in d.body)
    return d if has_link else d.with_(skip_reason="no link")


def blocklist(d: Draft, cfg) -> Draft:
    text = f"{d.title or ''} {d.body}".lower()
    hit = next((w for w in cfg.get("words", []) if w.lower() in text), None)
    return d.with_(skip_reason=f"blocked word: {hit}") if hit else d


def next_allowed(now: datetime, start: int, end: int, tz: str) -> datetime | None:
    """Returns the end of quiet hours if `now` is inside them, else None."""
    local = now.astimezone(ZoneInfo(tz))
    h = local.hour
    inside = (start <= h or h < end) if start > end else (start <= h < end)
    if not inside:
        return None
    wake = local.replace(hour=end, minute=0, second=0, microsecond=0)
    if wake <= local:
        wake += timedelta(days=1)
    return wake.astimezone(timezone.utc)


def quiet_hours(d: Draft, cfg) -> Draft:
    now = d.meta.get("now") or datetime.now(timezone.utc)
    wake = next_allowed(now, int(cfg.get("start", 22)), int(cfg.get("end", 7)), cfg.get("tz", "UTC"))
    return d.with_(not_before=wake) if wake else d


SKILLS = [
    Skill("require_link", "Require link", "guard", "Skips the post if there is no link.", require_link), # pyright: ignore[reportCallIssue]
    Skill("blocklist", "Blocklist", "guard", "Skips the post if it contains any listed word.", blocklist,
          {"words": "list of strings"}),
    Skill("quiet_hours", "Quiet hours", "guard", "Delays posts that would land inside quiet hours.", quiet_hours,
          {"start": "hour 0-23", "end": "hour 0-23", "tz": "IANA zone, e.g. America/Toronto"}),
]