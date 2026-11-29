import os

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

DSN = os.environ.get("DATABASE_URL", "postgresql://promo:promo@localhost:5432/promo")


def connect() -> psycopg.Connection:
    # autocommit: every write goes through an explicit conn.transaction() block
    return psycopg.connect(DSN, row_factory=dict_row, autocommit=True)


def log(conn, source: str, message: str, level: str = "info", **data) -> None:
    conn.execute(
        "insert into events (source, level, message, data) values (%s, %s, %s, %s)",
        (source, level, message, Jsonb(data)),
    )
    print(f"[{level}] {source}: {message}", flush=True)


def kill_switch_on(conn) -> bool:
    row = conn.execute("select value from settings where key = 'kill_switch'").fetchone()
    return bool(row and row["value"] is True)
