"""Step 1: find Spotify's JSON files and read them into one table.

Spotify offers two different exports, and both work here:

* "Account data" - the past year, arrives in days.
  Files: StreamingHistory_music_0.json, StreamingHistory_podcast_0.json, ...
* "Extended streaming history" - everything since you opened the account.
  Files: Streaming_History_Audio_2023-2024_1.json, ... (older exports: endsong_0.json)

Only the fields listed below are ever read. The IP address, username and device
details in the files are left where they are.
"""

from __future__ import annotations

import json
import zipfile
from collections.abc import Iterator
from fnmatch import fnmatch
from pathlib import Path

import pandas as pd

HISTORY_FILES = ("StreamingHistory*.json", "Streaming_History_*.json", "endsong_*.json")

# our column name -> Spotify's field name
EXTENDED_FIELDS = {
    "ended_at": "ts",
    "ms_played": "ms_played",
    "track": "master_metadata_track_name",
    "artist": "master_metadata_album_artist_name",
    "track_uri": "spotify_track_uri",
    "episode": "episode_name",
    "audiobook": "audiobook_title",
    "country": "conn_country",
    "reason_end": "reason_end",
    "skipped": "skipped",
    "offline": "offline",
    "offline_timestamp": "offline_timestamp",
}
ACCOUNT_FIELDS = {
    "ended_at": "endTime",
    "ms_played": "msPlayed",
    "track": "trackName",
    "artist": "artistName",
    "episode": "episodeName",
    "audiobook": "audiobookName",
}
COLUMNS = ["source", *EXTENDED_FIELDS]


class ExportError(Exception):
    """A file looked like a Spotify export but could not be read."""


def find_history_files(folder: Path) -> list[Path]:
    """All history files and zips in a folder, including subfolders."""
    if not folder.exists():
        return []
    return sorted(
        path
        for path in folder.rglob("*")
        if path.is_file() and (_is_history(path.name) or path.suffix.lower() == ".zip")
    )


def load_exports(folder: Path) -> pd.DataFrame:
    """Read every export in a folder into one table, one row per record."""
    rows: list[dict] = []
    for name, content in _read_files(folder):
        rows.extend(_parse(name, content))

    table = pd.DataFrame(rows, columns=COLUMNS)
    table["ended_at"] = pd.to_datetime(table["ended_at"], utc=True, format="ISO8601")
    # Plain UTC without a zone attached; SQL converts it to local time later.
    table["ended_at"] = table["ended_at"].dt.tz_localize(None)
    table["ms_played"] = pd.to_numeric(table["ms_played"]).fillna(0).astype("int64")
    table["offline_timestamp"] = pd.to_numeric(table["offline_timestamp"]).astype("Int64")
    for column in ("skipped", "offline"):
        table[column] = table[column].astype("boolean")
    text = ["source", "track", "artist", "track_uri", "episode", "audiobook", "country"]
    for column in [*text, "reason_end"]:
        table[column] = table[column].astype("string")
    return table


def _is_history(filename: str) -> bool:
    return any(fnmatch(filename, pattern) for pattern in HISTORY_FILES)


def _read_files(folder: Path) -> Iterator[tuple[str, bytes]]:
    for path in find_history_files(folder):
        if path.suffix.lower() != ".zip":
            yield path.name, path.read_bytes()
            continue
        try:
            with zipfile.ZipFile(path) as archive:
                for member in archive.namelist():
                    if _is_history(Path(member).name):
                        yield f"{path.name}/{member}", archive.read(member)
        except zipfile.BadZipFile as error:
            raise ExportError(f"{path.name} is not a complete zip file.") from error


def _parse(name: str, content: bytes) -> Iterator[dict]:
    try:
        records = json.loads(content.decode("utf-8-sig"))
    except ValueError as error:
        raise ExportError(f"{name} is not valid JSON. Was the download interrupted?") from error
    if not isinstance(records, list):
        raise ExportError(f"{name} does not contain a list of plays.")

    for record in records:
        # The two exports are told apart by their fields, not by the file name.
        if "ts" in record:
            source, fields = "extended", EXTENDED_FIELDS
        elif "endTime" in record:
            source, fields = "account", ACCOUNT_FIELDS
        else:
            raise ExportError(f"{name} has records in a format this dashboard doesn't know.")
        yield {"source": source, **{ours: record.get(theirs) for ours, theirs in fields.items()}}
