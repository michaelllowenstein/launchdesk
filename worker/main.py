
"""Worker loop: sync skill catalog, plan due campaigns, publish due posts.  python -m worker.main [--once]"""
import os
import sys
import time

from psycopg.types.json import Jsonb

from . import preview
from .db import connect, log
from .planner import plan_due
from .publisher import publish_due, recover_stuck
from .skills import REGISTRY

TICK = int(os.environ.get("TICK_SECONDS", "30"))


def sync_skills(conn) -> None:
    with conn.transaction():
        for s in REGISTRY.values():
            conn.execute(
                """insert into skills (key, name, kind, description, config_schema, version, synced_at)
                   values (%s, %s, %s, %s, %s, %s, now())
                   on conflict (key) do update set name = excluded.name, kind = excluded.kind,
                     description = excluded.description, config_schema = excluded.config_schema,
                     version = excluded.version, synced_at = now()""",
                (s.key, s.name, s.kind, s.description, Jsonb(dict(s.config_schema)), s.version),
            )


def tick(conn) -> None:
    recover_stuck(conn)
    created = plan_due(conn)
    sent = publish_due(conn)
    if created or sent:
        print(f"tick: planned {created}, sent {sent}", flush=True)


def main() -> None:
    once = "--once" in sys.argv
    with connect() as conn:
        sync_skills(conn)
        with conn.transaction():
            log(conn, "worker", f"started with {len(REGISTRY)} skills")
    if not once:
        preview.start(int(os.environ.get("PREVIEW_PORT", "8090")))
    while True:
        try:
            with connect() as conn:
                tick(conn)
        except Exception as e:  # keep the loop alive; the error lands in the activity log when possible
            print(f"tick error: {e!r}", flush=True)
            try:
                with connect() as conn, conn.transaction():
                    log(conn, "worker", f"tick error: {e!r}"[:300], "error")
            except Exception:
                pass
        if once:
            return
        time.sleep(TICK)


if __name__ == "__main__":
    main()