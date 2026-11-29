
"""Turns due campaigns into posts by running each bot's skill pipeline per channel."""
from datetime import datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from .db import log
from .skills import Draft, render, run_pipeline

CADENCE = {"daily": timedelta(days=1), "weekly": timedelta(weeks=1)}


def load_steps(conn, bot_id):
    rows = conn.execute(
        "select skill_key, config from bot_skills where bot_id = %s and enabled order by position", (bot_id,)
    ).fetchall()
    return [(r["skill_key"], r["config"]) for r in rows]


def load_channels(conn, bot_id):
    return conn.execute(
        """select c.* from bot_channels bc join channels c on c.id = bc.channel_id
           where bc.bot_id = %s and c.enabled order by c.name""",
        (bot_id,),
    ).fetchall()


def build(app, bot, channel, campaign, steps) -> Draft:
    return run_pipeline(Draft(app=app, bot=bot, channel=channel, campaign=campaign), steps)


def initial_status(bot, channel) -> str:
    if channel["kind"] == "manual":
        return "manual_ready"
    return "approved" if bot["approval_mode"] == "auto" else "pending_approval"


def advance(campaign, now: datetime):
    step = CADENCE.get(campaign["cadence"])
    nxt = now + step if step else None
    if nxt is None or (campaign["ends_at"] and nxt > campaign["ends_at"]):
        return "done", None
    return "running", nxt


def plan_due(conn) -> int:
    now = datetime.now(timezone.utc)
    created = 0
    with conn.transaction():
        due = conn.execute(
            """select c.*, to_jsonb(a.*) as app, to_jsonb(b.*) as bot
               from campaigns c join apps a on a.id = c.app_id join bots b on b.id = c.bot_id
               where c.status = 'running' and b.status = 'active'
                 and coalesce(c.next_run_at, c.starts_at) <= now()
               order by c.next_run_at nulls first
               for update of c skip locked limit 20"""
        ).fetchall()
        for c in due:
            app, bot = c.pop("app"), c.pop("bot")
            steps = load_steps(conn, bot["id"])
            channels = load_channels(conn, bot["id"])
            if not channels:
                log(conn, "planner", f"campaign '{c['name']}' has no enabled channels", "warn", campaign_id=str(c["id"]))
            for ch in channels:
                d = build(app, bot, ch, c, steps)
                if d.skip_reason:
                    log(conn, "planner", f"skipped {ch['name']}: {d.skip_reason}", campaign_id=str(c["id"]))
                    continue
                conn.execute(
                    """insert into posts (campaign_id, bot_id, channel_id, app_id, status, title, body, meta, scheduled_for)
                       values (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (c["id"], bot["id"], ch["id"], app["id"], initial_status(bot, ch), d.title, render(d),
                     Jsonb({k: v for k, v in d.meta.items() if k != "now"}), d.not_before or now),
                )
                created += 1
            status, nxt = advance(c, now)
            conn.execute(
                "update campaigns set run_count = run_count + 1, status = %s, next_run_at = %s where id = %s",
                (status, nxt, c["id"]),
            )
            log(conn, "planner", f"ran campaign '{c['name']}' ({len(channels)} channels)", campaign_id=str(c["id"]))
    return created