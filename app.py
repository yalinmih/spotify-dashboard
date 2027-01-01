"""The dashboard page. Start it with: streamlit run app.py"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

from dashboard import charts, settings
from dashboard.database import build_database, load_sql, run_query
from dashboard.load import ExportError, find_history_files
from dashboard.sample import write_sample_export

OWN_DATA_GUIDE = "https://github.com/yalinmih/spotify-dashboard#use-your-own-data"

st.set_page_config(page_title="Spotify listening dashboard", page_icon="🎧", layout="wide")
st.markdown(
    "<style>.block-container {max-width: 1120px; padding-top: 3.5rem;}</style>",
    unsafe_allow_html=True,
)


def main() -> None:
    folder, is_sample = choose_data()
    try:
        db = open_database(folder, fingerprint(folder))
    except ExportError as error:
        st.error(f"{error} Check the files in `data/raw` and reload the page.")
        st.stop()

    about = run_query(db, "about_data").iloc[0]
    if about["music_records"] == 0:
        st.error(
            "The files in `data/raw` were read, but there are no songs in them. "
            "Look for files called `StreamingHistory_music_…` or `Streaming_History_Audio_…`."
        )
        st.stop()

    st.title("Spotify listening dashboard")
    headline = st.empty()
    if is_sample:
        st.info(
            "This is sample data with made-up artists. Want to see your own? "
            f"[Here's how]({OWN_DATA_GUIDE}).",
            icon="🧪",
        )

    first_day, last_day = about["first_day"].date(), about["last_day"].date()
    start, end, rank_by = filters(first_day, last_day)
    period = {"start": start, "end": end}
    grain = pick_grain(start, end)
    colors = charts.DARK if st.context.theme.type == "dark" else charts.LIGHT

    summary = run_query(db, "summary", **period).iloc[0]
    if summary["plays"] == 0:
        st.warning("Nothing was played in this period. Pick a longer one.")
        st.stop()

    artists = run_query(db, "top_artists", rank_by=rank_by, **period)
    phases = run_query(db, "late_night_phases", **period)
    headline.markdown(write_headline(summary, artists, phases))

    show_summary(summary)
    show_listening(db, period, grain, colors)
    show_top_lists(db, artists, period, rank_by, colors)
    show_eras(db, period, grain, colors)
    show_rhythm(db, period, colors)
    show_late_nights(db, phases, period, colors)
    show_repeats_and_skips(db, period, bool(about["has_skips"]))
    show_discoveries(db, period, grain, colors)
    show_about(about)


# --- data ------------------------------------------------------------------


def choose_data() -> tuple[Path, bool]:
    """Your own export if there is one, otherwise the sample."""
    if find_history_files(settings.RAW_DATA):
        return settings.RAW_DATA, False
    if not find_history_files(settings.SAMPLE_DATA):
        with st.spinner("Making sample data…"):
            write_sample_export(settings.SAMPLE_DATA)
    return settings.SAMPLE_DATA, True


def fingerprint(folder: Path) -> tuple:
    """Changes whenever a file is added, removed or replaced."""
    stats = [(path, path.stat()) for path in find_history_files(folder)]
    return tuple((str(path), stat.st_size, stat.st_mtime_ns) for path, stat in stats)


@st.cache_resource(max_entries=1, show_spinner="Reading your listening history…")
def open_database(folder: Path, files: tuple) -> duckdb.DuckDBPyConnection:
    """Runs once per set of files; `files` is only there to notice changes."""
    return build_database(folder)


# --- filters ---------------------------------------------------------------


def filters(first_day: date, last_day: date) -> tuple[date, date, str]:
    years = [str(year) for year in range(last_day.year, first_day.year - 1, -1)]
    options = ["All time", "Last 12 months", *years, "Custom"]
    left, middle, right = st.columns([2, 2, 3])
    choice = left.selectbox("Period", options)
    rank_by = middle.segmented_control(
        "Rank by", ["Hours", "Plays"], default="Hours", required=True
    )

    start, end = first_day, last_day
    if choice == "Last 12 months":
        start = max(first_day, last_day - timedelta(days=364))
    elif choice in years:
        start = max(first_day, date(int(choice), 1, 1))
        end = min(last_day, date(int(choice), 12, 31))
    elif choice == "Custom":
        picked = right.date_input(
            "From and to", (first_day, last_day), min_value=first_day, max_value=last_day
        )
        if len(picked) != 2:
            st.info("Pick an end date too.")
            st.stop()
        start, end = picked
    return start, end, rank_by.lower()


def pick_grain(start: date, end: date) -> str:
    days = (end - start).days
    if days <= 120:
        return "week"
    return "month" if days <= 3 * 366 else "quarter"


# --- sections --------------------------------------------------------------


def write_headline(summary: pd.Series, artists: pd.DataFrame, phases: pd.DataFrame) -> str:
    favourite = escape(artists.iloc[0]["artist"])
    text = f"{hours(summary['hours'])} of music, and more **{favourite}** than anyone else."
    if len(phases):
        latest = phases.loc[phases["night_share"].idxmax()]
        text += (
            f" The nights ran latest from {day(latest['first_day'])} to"
            f" {day(latest['last_day'])}, with {latest['night_share']:.0%} of the listening"
            " after midnight."
        )
    return text


def show_summary(summary: pd.Series) -> None:
    st.space("small")
    streak = int(summary["longest_streak"])
    tiles = [
        ("Hours listened", f"{summary['hours']:,.0f}", None),
        ("Songs played", f"{summary['plays']:,.0f}", "Plays of 30 seconds or more"),
        ("Artists", f"{summary['artists']:,.0f}", None),
        ("Longest streak", f"{streak:,} {'day' if streak == 1 else 'days'}", "Days in a row"),
        ("After midnight", f"{summary['late_night_share'] or 0:.0%}", "Midnight to 5 am"),
    ]
    for column, (label, value, help_text) in zip(st.columns(len(tiles)), tiles, strict=True):
        column.metric(label, value, help=help_text)


def show_listening(db, period: dict, grain: str, colors: charts.Colors) -> None:
    st.subheader(f"Listening by {grain}")
    data = run_query(db, "listening_over_time", grain=grain, **period)
    draw(charts.listening_over_time(data, colors, grain))
    show_data(data, "listening_over_time")


def show_top_lists(db, artists, period: dict, rank_by: str, colors: charts.Colors) -> None:
    tracks = run_query(db, "top_tracks", rank_by=rank_by, **period)
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader(f"Top artists by {rank_by}")
        draw(charts.ranking(artists, colors, "artist", rank_by))
        show_data(artists, "top_artists")
    with right:
        st.subheader(f"Top songs by {rank_by}")
        draw(charts.ranking(tracks, colors, "track", rank_by))
        show_data(tracks, "top_tracks")


def show_eras(db, period: dict, grain: str, colors: charts.Colors) -> None:
    st.subheader("Artist eras")
    st.caption(
        "Your 12 most played artists, by when they peaked. "
        f"A dot marks the top artist of the {grain}."
    )
    data = run_query(db, "artist_eras", grain=grain, **period)
    draw(charts.artist_eras(data, colors, grain))
    show_data(data, "artist_eras")


def show_rhythm(db, period: dict, colors: charts.Colors) -> None:
    st.subheader("Your week in music")
    st.caption("Average minutes per hour, on the local clock of wherever you were.")
    data = run_query(db, "week_rhythm", **period)
    draw(charts.week_rhythm(data, colors))
    show_data(data, "week_rhythm")


def show_late_nights(db, phases: pd.DataFrame, period: dict, colors: charts.Colors) -> None:
    st.subheader("Late-night phases")
    weeks = run_query(db, "late_night_weeks", **period)
    if len(phases):
        st.caption(
            "Violet weeks are a phase: at least two in a row with double your usual share "
            "of listening after midnight."
        )
    else:
        st.caption("No phases here: no two weeks in a row had double your usual share.")
    draw(charts.late_nights(weeks, colors))
    if len(phases):
        st.dataframe(
            phases.assign(night_share=phases["night_share"] * 100),
            hide_index=True,
            column_config={
                "first_day": st.column_config.DateColumn("From", format="D MMM YYYY"),
                "last_day": st.column_config.DateColumn("To", format="D MMM YYYY"),
                "weeks": "Weeks",
                "night_hours": st.column_config.NumberColumn("Hours after midnight", format="%.0f"),
                "night_share": st.column_config.NumberColumn("Share of listening", format="%.0f%%"),
                "top_artist": "Soundtrack",
            },
        )
    show_data(weeks, "late_night_weeks")


def show_repeats_and_skips(db, period: dict, has_skips: bool) -> None:
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("On repeat")
        st.caption("The most plays of one song within seven days.")
        data = run_query(db, "obsessions", **period)
        st.dataframe(
            data[["track", "artist", "last_day", "plays_in_week"]],
            hide_index=True,
            column_config={
                "track": "Song",
                "artist": "Artist",
                "last_day": st.column_config.DateColumn("Week to", format="D MMM YYYY"),
                "plays_in_week": st.column_config.NumberColumn("Plays", width="small"),
            },
        )
        show_sql("obsessions")
    with right:
        st.subheader("Often skipped")
        if not has_skips:
            st.caption("Skips are only in the extended streaming history, not in the account data.")
            return
        data = run_query(db, "skips", **period)
        if data.empty:
            st.caption("No song came on 10 times and was skipped at least half of them.")
            return
        st.caption("Came on at least 10 times, skipped at least half of them.")
        st.dataframe(
            data[["track", "artist", "times_started", "skip_rate"]].assign(
                skip_rate=data["skip_rate"] * 100
            ),
            hide_index=True,
            column_config={
                "track": "Song",
                "artist": "Artist",
                "times_started": st.column_config.NumberColumn("Came on", width="small"),
                "skip_rate": st.column_config.NumberColumn(
                    "Skipped", format="%.0f%%", width="small"
                ),
            },
        )
        show_sql("skips")


def show_discoveries(db, period: dict, grain: str, colors: charts.Colors) -> None:
    st.subheader("New artists")
    data = run_query(db, "discoveries", grain=grain, **period)
    if data.empty:
        st.caption(
            "Nothing to show: the first 90 days of data are left out, everything is new then."
        )
        return
    if data["stayed"].sum() + data["passed_by"].sum() == 0:
        st.caption("No new artists in this period.")
        return
    st.caption("Artists you heard for the first time. The first 90 days of data are left out.")
    draw(charts.discoveries(data, colors, grain))
    show_data(data, "discoveries")


def show_about(about: pd.Series) -> None:
    span = f"{day(about['first_day'])} to {day(about['last_day'])}"
    with st.expander("About this data"):
        st.markdown(
            f"""
- **{about["records_in_files"]:,}** records from {span}
- **{about["repeated_records"]:,}** were repeats or covered by both exports, and were removed
- **{about["nameless_records"]:,}** have no song name in Spotify's files and are not counted
- **{hours(about["spoken_hours"])}** of podcasts and audiobooks are not part of the charts
- A play counts from 30 seconds, like on Spotify. Hours include shorter plays too.
- Times are local. Records without a country use {settings.HOME_TIMEZONE}.
"""
        )


# --- small helpers ---------------------------------------------------------


def draw(chart) -> None:
    st.altair_chart(chart, width="stretch", theme=None)


def show_data(data: pd.DataFrame, query: str) -> None:
    dates = {
        column: st.column_config.DateColumn(format="YYYY-MM-DD")
        for column in data.select_dtypes("datetime")
    }
    with st.expander("Data and SQL"):
        st.dataframe(data, hide_index=True, column_config=dates)
        st.code(load_sql(query), language="sql")


def show_sql(query: str) -> None:
    with st.expander("SQL"):
        st.code(load_sql(query), language="sql")


def hours(value: float) -> str:
    return f"{value:,.0f} {'hour' if round(value) == 1 else 'hours'}"


def day(value) -> str:
    return f"{value.day} {value:%B %Y}"


def escape(text: str) -> str:
    """Artist names can contain characters that mean something in Markdown."""
    return "".join(f"\\{char}" if char in r"\`*_{}[]()#+-.!|$~<>:" else char for char in text)


main()
