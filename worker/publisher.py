
"""Claims approved posts, applies guardrails, sends them. Network calls happen outside the claim transaction."""
from datetime import datetime, timedelta, timezone

import httpx

from .channels import PUBLISHERS, ChannelError
from .db import kill_switch_on, log
from .guardrails import channel_history, decide

MAX_ATTEMPTS = 3


def recover_stuck(conn) -> None:
    with conn.transaction():
        conn.execute(
            """update posts set status = 'approved', updated_at = now()
               where status = 'publishing' and updated_at < now() - interval '10 minutes'"""
        )


def claim(conn, limit: int = 10) -> list[dict]:
    now = datetime.now(timezone.utc)
    claimed, seen_channels = [], set()
    with conn.transaction():
        killed = kill_switch_on(conn)
        rows = conn.execute(
            """select p.*, to_jsonb(c.*) as channel from posts p join channels c on c.id = p.channel_id
               where p.status = 'approved' and p.scheduled_for <= now()
               order by p.scheduled_for for update of p skip locked limit %s""",
            (limit,),
        ).fetchall()
        for p in rows:
            ch = p["channel"]
            if ch["id"] in seen_channels:  # one post per channel per tick keeps caps and gaps exact
                continue
            seen_channels.add(ch["id"])
            d = decide(now, ch, channel_history(conn, ch["id"], p["content_hash"]), killed)
            if d.action == "defer":
                conn.execute("update posts set scheduled_for = %s, updated_at = now() where id = %s", (d.retry_at, p["id"]))
            elif d.action == "skip":
                conn.execute("update posts set status = 'skipped', error = %s, updated_at = now() where id = %s", (d.reason, p["id"]))
                log(conn, "publisher", f"skipped post on {ch['name']}: {d.reason}", post_id=str(p["id"]))
            else:
                conn.execute("update posts set status = 'publishing', attempts = attempts + 1, updated_at = now() where id = %s", (p["id"],))
                claimed.append(p)
    return claimed


def send(conn, p: dict) -> None:
    ch = p["channel"]
    publisher = PUBLISHERS.get(ch["kind"])
    try:
        if publisher is None:
            raise ChannelError(f"no publisher for kind '{ch['kind']}'")
        result = publisher(ch, p)
        with conn.transaction():
            conn.execute(
                """update posts set status = 'published', published_at = now(), external_url = %s, error = null, updated_at = now()
                   where id = %s""",
                (result.external_url, p["id"]),
            )
            log(conn, "publisher", f"published on {ch['name']}", post_id=str(p["id"]), url=result.external_url)
    except (ChannelError, httpx.HTTPError) as e:
        permanent = isinstance(e, ChannelError) or (
            isinstance(e, httpx.HTTPStatusError) and 400 <= e.response.status_code < 500 and e.response.status_code != 429
        )
        detail = e.response.text[:500] if isinstance(e, httpx.HTTPStatusError) else str(e)
        give_up = permanent or p["attempts"] + 1 >= MAX_ATTEMPTS
        retry_at = datetime.now(timezone.utc) + timedelta(minutes=5 * (p["attempts"] + 1))
        with conn.transaction():
            conn.execute(
                "update posts set status = %s, error = %s, scheduled_for = %s, updated_at = now() where id = %s",
                ("failed" if give_up else "approved", detail, retry_at, p["id"]),
            )
            log(conn, "publisher", f"{'failed' if give_up else 'will retry'} on {ch['name']}: {detail[:120]}",
                "error" if give_up else "warn", post_id=str(p["id"]))


def publish_due(conn) -> int:
    posts = claim(conn)
    for p in posts:
        send(conn, p)
    return len(posts)