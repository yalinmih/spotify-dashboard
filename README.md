# 🎧 Spotify Listening Dashboard

Turns your Spotify data export into a dashboard: what you listened to, when, and which songs you couldn't stop playing.

**[▶ Open the live dashboard](https://yalin-spotify.streamlit.app)**. Nothing to install. It shows sample data with made-up artists.

To see your own listening, [run it on your computer](#-running-the-project). Your data stays there.

## 📦 Technologies

- `Python` reads the export and runs the page
- `SQL` and `DuckDB` clean the data and answer every question
- `pandas` carries the results from the database to the charts
- `Streamlit` for the page, `Altair` for the charts
- `pytest` and `GitHub Actions` run the tests on every push

## ✨ Features

- **Your history as a sound wave:** every week at a glance, with the hours after midnight below the line
- **Top artists and songs**, by hours or by plays
- **Artist eras:** who you had a phase with, and when
- **Your week in music:** the days and hours you listen most
- **Late-night phases:** weeks in a row with unusually much listening after midnight
- **On repeat, often skipped and new favourites**
- **Any period:** all time, a single year or your own dates
- **Show the SQL:** one switch reveals the query and the data behind every section

## 🛠️ The process

**1. Sample data first.** Spotify can take up to 30 days to send an export. So the project started with a script that makes a fake one in the same format, including its quirks: repeated records, songs without a name, offline plays logged hours later.

**2. Cleaning.** Spotify logs when a song *ended*, in UTC. Each play is moved back to its start, then to the local clock of the country it was played in. A day runs from 5 am to 5 am, so a song at 1:30 on Saturday still belongs to Friday night.

**3. One SQL file per question.** The page only draws what the queries return, so each answer can be read and tested on its own.

**4. Finding late-night phases.** A phase is two or more weeks in a row in which the share of listening after midnight is at least double your usual (median) week. The query finds these runs by comparing two row numbers, a pattern known as "gaps and islands".

**5. Testing.** The tests use small examples with answers worked out by hand, plus broken files and both export formats at once. The main totals are also counted a second time in plain Python, without SQL.

```
Spotify's files → load.py → build_plays.sql → one .sql file per question → app.py
```

## 🚀 Running the project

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

### Use your own data

1. Request your data on Spotify's [account privacy page](https://www.spotify.com/account/privacy/).
   - **Account data** covers the past year and takes about 5 days. It has no skips and no countries, so times use the zone in `dashboard/settings.py` (Berlin by default).
   - **Extended streaming history** covers everything since you joined and can take 30 days.
2. Put the zip into `data/raw`. No need to unzip it. If you have both, put both in.
3. Reload the page.

Spotify's files contain your IP address and username. The dashboard never reads those fields, and `.gitignore` keeps everything in `data/` out of Git.

### Run the tests

```bash
pip install -r requirements-dev.txt
pytest
```

---

A play counts from 30 seconds, [like on Spotify](https://support.spotify.com/artists/article/how-we-count-streams/). This project is not affiliated with Spotify.
