"""Step 2: clean the raw table with SQL, then answer questions with SQL.

Every question the dashboard asks is one file in the sql/ folder.
"""

import re
from pathlib import Path

import duckdb
import pandas as pd

from . import settings
from .load import load_exports
from .timezones import COUNTRY_TIMEZONES


def build_database(folder: Path) -> duckdb.DuckDBPyConnection:
    """Load a folder of exports into an in-memory database with a clean `plays` table."""
    tables = {
        "raw": load_exports(folder),
        "country_timezones": pd.DataFrame(
            COUNTRY_TIMEZONES.items(), columns=["country", "timezone"]
        ),
    }
    db = duckdb.connect()
    for name, table in tables.items():
        db.register("incoming", table)
        db.execute(f"CREATE TABLE {name} AS FROM incoming")
        db.unregister("incoming")

    db.execute(
        load_sql("build_plays"),
        {
            "home_timezone": settings.HOME_TIMEZONE,
            "min_play_ms": settings.MIN_PLAY_MS,
            "night_ends_at": settings.NIGHT_ENDS_AT,
        },
    )
    db.execute("CREATE VIEW music AS FROM plays WHERE kind = 'music'")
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
