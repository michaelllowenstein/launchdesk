
"""Checks run right before a post is sent. Pure decision + one DB read helper."""
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Decision:
    action: str  # ok | defer | skip
    reason: str = ""
    retry_at: datetime | None = None


DUPLICATE_WINDOW = timedelta(days=30)


def channel_history(conn, channel_id, content_hash) -> dict:
    return conn.execute(
        """select
             count(*) filter (where published_at >= date_trunc('day', now()))           as today,
             max(published_at)                                                          as last_at,
             bool_or(content_hash = %s and published_at > now() - %s::interval)         as duplicate
           from posts where channel_id = %s and status = 'published'""",
        (content_hash, f"{DUPLICATE_WINDOW.days} days", channel_id),
    ).fetchone()


def decide(now: datetime, channel: dict, history: dict, kill_switch: bool) -> Decision:
    if kill_switch:
        return Decision("defer", "kill switch is on", now + timedelta(minutes=15))
    if not channel.get("enabled"):
        return Decision("defer", "channel disabled", now + timedelta(hours=1))
    if history.get("duplicate"):
        return Decision("skip", "same text already published on this channel in the last 30 days")
    if history.get("today", 0) >= channel["daily_cap"]:
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
        return Decision("defer", f"daily cap of {channel['daily_cap']} reached", tomorrow)
    last = history.get("last_at")
    gap = timedelta(minutes=channel["min_interval_minutes"])
    if last and now - last < gap:
        return Decision("defer", "too soon after the last post", last + gap)
    return Decision("ok")