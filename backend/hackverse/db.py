import sqlite3
from datetime import datetime
from pathlib import Path

from flask import current_app, g

TIME_FMT = "%Y-%m-%dT%H:%M"


def now():
    """Server local time, in the same text format the date inputs use."""
    return datetime.now().strftime(TIME_FMT)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql, *args):
    return get_db().execute(sql, args).fetchall()


def one(sql, *args):
    return get_db().execute(sql, args).fetchone()


def execute(sql, *args):
    conn = get_db()
    cur = conn.execute(sql, args)
    conn.commit()
    return cur.lastrowid


def init_db():
    columns = [row["name"] for row in query("PRAGMA table_info(teams)")]
    if columns and "statement_id" not in columns:
        raise SystemExit("This database was made by an older version of HackVerse. "
                         "Delete the 'instance' folder, then run seed.py again.")
    files = [row["name"] for row in query("PRAGMA table_info(files)")]
    if files and "kind" not in files:  # databases from the previous version
        get_db().execute("ALTER TABLE files ADD COLUMN kind TEXT NOT NULL DEFAULT 'extra'")
    get_db().executescript(Path(__file__).with_name("schema.sql").read_text())
