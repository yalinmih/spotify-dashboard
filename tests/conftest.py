import json

import pytest

from dashboard.database import build_database


def extended(ts, ms=200_000, track="Song", artist="Artist", **other):
    """One record like the ones in the extended streaming history."""
    return {
        "ts": ts,
        "username": "someone",
        "platform": "ios",
        "ms_played": ms,
        "conn_country": "DE",
        "ip_addr": "192.0.2.77",
        "master_metadata_track_name": track,
        "master_metadata_album_artist_name": artist,
        "spotify_track_uri": f"spotify:track:{artist}{track}",
        "episode_name": None,
        "reason_end": "trackdone",
        "skipped": False,
        "offline": False,
        "offline_timestamp": None,
        **other,
    }


def account(end_time, ms=200_000, track="Song", artist="Artist"):
    """One record like the ones in the account data."""
    return {"endTime": end_time, "artistName": artist, "trackName": track, "msPlayed": ms}


@pytest.fixture
def load(tmp_path):
    """Write files into a folder and build the database from them."""

    def _load(**files):
        for name, records in files.items():
            text = records if isinstance(records, str) else json.dumps(records)
            (tmp_path / f"{name}.json").write_text(text, encoding="utf-8")
        return build_database(tmp_path)

    _load.folder = tmp_path
    return _load
