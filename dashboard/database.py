"""Step 2: clean the raw table with SQL, then answer questions with SQL.

Every question the dashboard asks is one file in the sql/ folder.
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd

from . import settings
from .load import load_exports
from .timezones import COUNTRY_TIMEZONES


def build_database(
    folder: Path, home_timezone: str = settings.HOME_TIMEZONE
) -> duckdb.DuckDBPyConnection:
    """Load a folder of exports into an in-memory database with a clean `plays` table."""
    raw = load_exports(folder)
    timezones = pd.DataFrame(COUNTRY_TIMEZONES.items(), columns=["country", "timezone"])

    db = duckdb.connect()
    db.register("raw_table", raw)
    db.register("timezone_table", timezones)
    db.execute("CREATE TABLE raw AS SELECT * FROM raw_table")
    db.execute("CREATE TABLE country_timezones AS SELECT * FROM timezone_table")
    db.unregister("raw_table")
    db.unregister("timezone_table")

    db.execute(
        load_sql("build_plays"),
        {
            "home_timezone": home_timezone,
            "min_play_ms": settings.MIN_PLAY_MS,
            "night_ends_at": settings.NIGHT_ENDS_AT,
        },
    )
    db.execute("CREATE VIEW music AS SELECT * FROM plays WHERE kind = 'music'")
    return db


def load_sql(name: str) -> str:
    """Read sql/<name>.sql. A line like {{ other_file }} is replaced by that file."""
    text = (settings.SQL_FOLDER / f"{name}.sql").read_text(encoding="utf-8").strip()
    return re.sub(r"\{\{ (\w+) \}\}", lambda match: load_sql(match[1]), text)


def run_query(db: duckdb.DuckDBPyConnection, name: str, **params) -> pd.DataFrame:
    """Run one file from the sql/ folder and return the result as a table."""
    sql = load_sql(name)
    used = {key: value for key, value in params.items() if re.search(rf"\${key}\b", sql)}
    # A cursor per query keeps two open browser tabs from getting in each other's way.
    return db.cursor().execute(sql, used).df()
