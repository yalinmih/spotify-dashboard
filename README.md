# Spotify listening dashboard

Turns your Spotify data export into a dashboard: what you listened to, when, and which songs you couldn't stop playing. It runs on your own computer, and your data stays there.

![The dashboard with sample data: headline numbers, listening by month, top artists and songs, and artist eras](docs/dashboard.png)

*Screenshots use sample data. The artists and songs are made up.*

## What it shows

- **Top artists and songs**, by hours or by plays
- **Artist eras**: who you had a phase with, and when
- **Your week in music**: the hours and days you listen most
- **Late-night phases**: stretches of weeks with unusually much listening after midnight
- **On repeat** and **often skipped** songs
- **New artists**, and which of them you came back to

Every chart comes with the SQL behind it, one click away.

![Late-night phases: weekly share of listening after midnight, with five phases highlighted](docs/late-nights.png)

## Run it

You need Python 3.11 or newer.

```bash
git clone https://github.com/yalinmih/spotify-dashboard.git
cd spotify-dashboard
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

It opens with sample data, so you can look around right away.

## Use your own data

1. Request your data on Spotify's [account privacy page](https://www.spotify.com/account/privacy/). Either package works:
   - **Account data** covers the past year and takes about 5 days.
   - **Extended streaming history** covers everything since you joined and can take 30 days.
2. Put the zip into `data/raw`. No need to unzip it.
3. Reload the page.

If you have both, put both in. The extended history is used where it exists, and the account data fills in the rest.

Spotify's files contain your IP address and username. The dashboard never reads those fields, and `.gitignore` keeps everything in `data/` out of Git.

## How it works

```
Spotify's JSON files  →  load.py  →  build_plays.sql  →  one .sql file per question  →  charts.py
```

| Part | What it does |
| --- | --- |
| `dashboard/load.py` | Reads both export formats, zipped or not |
| `sql/build_plays.sql` | Cleans the records and converts them to local time |
| `sql/*.sql` | One file for each question the dashboard answers |
| `dashboard/charts.py` | Turns the answers into charts |
| `app.py` | The page |
| `dashboard/sample.py` | Makes the sample export |

Built with Python, [DuckDB](https://duckdb.org), [Streamlit](https://streamlit.io) and [Altair](https://altair-viz.github.io).

## Details that matter

- **Local time.** Spotify logs in UTC, and it logs when a song *ended*. Each play is moved to its start and to the clock of the country it was played in. Without this, "late night" would be off by hours.
- **Offline plays** are logged once the phone is back online. They are put back to when they happened.
- **What counts as a play:** 30 seconds or more, [the same rule Spotify uses](https://support.spotify.com/artists/article/how-we-count-streams/). Hours include shorter plays too.
- **What counts as a late-night phase:** two or more weeks in a row in which the share after midnight is at least double your median week.
- **Songs are matched by name**, because the same song has a different ID on every single, album and deluxe edition.

## Limits

- Account data has no country and no skips. Its times use the zone set in `dashboard/settings.py` (Berlin by default).
- Countries with several time zones, like the US, use the one most people live in.
- Some records in Spotify's export have no song name. They are left out, and "About this data" at the bottom of the page says how many.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

This project is not affiliated with Spotify.
