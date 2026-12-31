"""Everything you might want to change lives here."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DATA = ROOT / "data" / "raw"
SAMPLE_DATA = ROOT / "data" / "sample"
SQL_FOLDER = ROOT / "sql"

# Spotify stores every timestamp in UTC. When a record says which country it was
# played in, that country's clock is used. When it doesn't (the smaller "Account
# data" export never does), this one is.
HOME_TIMEZONE = "Europe/Berlin"

# Spotify itself counts a stream after 30 seconds.
MIN_PLAY_MS = 30_000

# "Late night" is midnight until this hour.
NIGHT_ENDS_AT = 5
