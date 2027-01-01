"""The dashboard page. Start it with: streamlit run app.py"""

from datetime import date, timedelta
from html import escape
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

from dashboard import charts, settings
from dashboard.database import build_database, load_sql, run_query
from dashboard.load import ExportError, find_history_files
from dashboard.sample import write_sample_export
from dashboard.text import hours, markdown, span

OWN_DATA_GUIDE = "https://github.com/yalinmih/spotify-dashboard#use-your-own-data"


def main() -> None:
    st.set_page_config(page_title="Spotify listening dashboard", page_icon="🎧", layout="wide")
    st.html(settings.ROOT / "dashboard" / "style.css")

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

    period, rank_by, show_sql = top_row(about, is_sample)
    page = Page(db, period, rank_by, show_sql)
    page.headline()
    page.timeline()
    page.favourites()
    page.eras()
    page.week()
    page.late_nights()
    page.details(has_skips=bool(about["has_skips"]))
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


def top_row(about: pd.Series, is_sample: bool) -> tuple[dict, str, bool]:
    """The name of the page on the left, the controls on the right."""
    first_day, last_day = about["first_day"].date(), about["last_day"].date()
    with st.container(horizontal=True, vertical_alignment="center", gap="medium"):
        with st.container(width="stretch", gap=None):
            st.markdown("**Spotify listening dashboard**")
            if is_sample:
                st.caption(f"Sample data, made-up artists. [Use your own]({OWN_DATA_GUIDE})")
        show_sql = st.toggle("Show the SQL")
        rank_by = st.segmented_control(
            "Rank by",
            ["Hours", "Plays"],
            default="Hours",
            required=True,
            label_visibility="collapsed",
        )
        years = [str(year) for year in range(last_day.year, first_day.year - 1, -1)]
        choice = st.selectbox(
            "Period",
            ["All time", "Last 12 months", *years, "Custom"],
            label_visibility="collapsed",
            width=170,
        )

    start, end = first_day, last_day
    if choice == "Last 12 months":
        start = max(first_day, last_day - timedelta(days=364))
    elif choice in years:
        start = max(first_day, date(int(choice), 1, 1))
        end = min(last_day, date(int(choice), 12, 31))
    elif choice == "Custom":
        with st.container(horizontal=True, horizontal_alignment="right"):
            picked = st.date_input(
                "From and to",
                (first_day, last_day),
                min_value=first_day,
                max_value=last_day,
                width=260,
            )
        if len(picked) != 2:
            st.info("Pick an end date too.")
            st.stop()
        start, end = picked
    return {"start": start, "end": end}, rank_by.lower(), show_sql


# --- sections --------------------------------------------------------------


class Page:
    """The sections of the page, top to bottom, for one period."""

    def __init__(self, db: duckdb.DuckDBPyConnection, period: dict, rank_by: str, show_sql: bool):
        self.db = db
        self.period = period
        self.rank_by = rank_by
        self.show_sql = show_sql
        self.days = (period["end"] - period["start"]).days + 1
        self.colors = charts.DARK if st.context.theme.type == "dark" else charts.LIGHT

    def ask(self, query: str, **params) -> pd.DataFrame:
        return run_query(self.db, query, rank_by=self.rank_by, **self.period, **params)

    def headline(self) -> None:
        summary = self.ask("summary").iloc[0]
        if summary["plays"] == 0:
            st.warning("Nothing was played in this period. Pick a longer one.")
            st.stop()

        favourite = self.ask("top_artists")["artist"][0]
        st.title(
            f"{hours(summary['hours'])} of music, and more {markdown(favourite)} than anyone else",
            anchor=False,
        )
        text = f"{span(self.period['start'], self.period['end'])}."
        phases = self.ask("late_night_phases")
        if len(phases):
            latest = phases.loc[phases["night_share"].idxmax()]
            text += (
                f" The nights ran latest from {span(latest['first_day'], latest['last_day'])},"
                f" when {latest['night_share']:.0%} of it was after midnight."
            )
        st.markdown(text)
        self.summary = summary

    def timeline(self) -> None:
        grain = "day" if self.days <= 120 else "week" if self.days <= 1300 else "month"
        data = self.ask("timeline", grain=grain)
        draw(
            charts.timeline(data, self.colors, grain),
            f"Hours of music per {grain}, before midnight above the line and after midnight below.",
        )
        streak = int(self.summary["longest_streak"])
        with st.container(horizontal=True, gap="large"):
            for label, value in {
                "Plays": f"{self.summary['plays']:,.0f}",
                "Artists": f"{self.summary['artists']:,.0f}",
                "Longest streak": f"{streak:,} {'day' if streak == 1 else 'days'}",
                "After midnight": f"{self.summary['late_night_share']:.0%}",
            }.items():
                st.metric(label, value, width="content")
        self.behind("timeline", data)

    def favourites(self) -> None:
        left, right = st.columns(2, gap="large")
        for column, title, query, name in (
            (left, "Top artists", "top_artists", "artist"),
            (right, "Top songs", "top_tracks", "track"),
        ):
            data = self.ask(query)
            unit = "{:,} plays"
            if self.rank_by == "hours":
                unit = "{:,.0f} h" if data["hours"].max() >= 10 else "{:,.1f} h"
            with column:
                st.header(title, anchor=False)
                show_list(
                    data[name],
                    data["artist"] if name == "track" else None,
                    data[self.rank_by],
                    unit,
                    self.colors.music,
                )
                self.behind(query, data)

    def eras(self) -> None:
        if self.days < 60:
            return  # too short for an era
        grain = "week" if self.days <= 200 else "month"
        data = self.ask("artist_eras", grain=grain)
        st.header("Artist eras", anchor=False)
        st.caption("When your ten top artists had their moment. Higher means more hours.")
        draw(
            charts.artist_eras(data, self.colors, grain),
            f"Hours per {grain} for each of the ten top artists, in order of their best {grain}.",
        )
        self.behind("artist_eras", data)

    def week(self) -> None:
        data = self.ask("week_rhythm")
        st.header("Your week in music", anchor=False)
        st.caption(
            "Stronger colors mean more music, violet means after midnight."
            f" The busiest hour averages {data['minutes_per_day'].max():.0f} minutes."
        )
        draw(
            charts.week_rhythm(data, self.colors),
            "Average minutes of music for every hour of the week.",
        )
        self.behind("week_rhythm", data)

    def late_nights(self) -> None:
        weeks, phases = self.ask("late_night_weeks"), self.ask("late_night_phases")
        st.header("Late-night phases", anchor=False)
        usual = (
            f"In a usual week, {weeks['usual_share'][0]:.0%} of your listening is after midnight"
        )
        text = f"{usual} (dotted line)."
        if phases.empty:
            text += " No two weeks in a row had double that."
        else:
            text += " In the violet weeks it was at least double, two or more weeks in a row."
        if len(phases) > 6:
            text += f" These are the six strongest of {len(phases)} phases."
        st.caption(text)
        draw(
            charts.late_nights(weeks, self.colors),
            "Share of listening after midnight per week, with late-night phases in violet.",
        )
        if len(phases):
            phases = phases.nlargest(6, "night_share").sort_index()
            show_list(
                phases.apply(lambda row: span(row.first_day, row.last_day), axis=1),
                phases.apply(
                    lambda row: f"{hours(row.night_hours)} after midnight, led by {row.top_artist}",
                    axis=1,
                ),
                phases["night_share"],
                "{:.0%}",
                self.colors.night,
                full=1,
            )
        self.behind("late_night_weeks", weeks)

    def details(self, has_skips: bool) -> None:
        left, middle, right = st.columns(3, gap="large")
        with left:
            st.header("On repeat", anchor=False)
            st.caption("Most plays within seven days")
            data = self.ask("on_repeat")
            show_list(
                data["track"],
                data["artist"] + ", " + data["last_day"].map(lambda value: f"{value:%b\u00a0%Y}"),
                data["plays_in_week"],
                "{:,} plays",
                self.colors.music,
            )
            self.behind("on_repeat", data)
        with middle:
            st.header("Often skipped", anchor=False)
            data = self.ask("often_skipped")
            if not has_skips:
                st.caption("Only the extended streaming history says what you skipped.")
            elif data.empty:
                st.caption("No song came on ten times and was skipped half the time.")
            else:
                st.caption("At least half the times they came on")
                show_list(
                    data["track"],
                    data["artist"],
                    data["skip_rate"],
                    "{:.0%}",
                    self.colors.quiet,
                    full=1,
                )
                self.behind("often_skipped", data)
        with right:
            st.header("New favourites", anchor=False)
            data = self.ask("new_artists")
            if data.empty:
                st.caption(
                    "No new artist reached ten plays."
                    " The first 90 days of your history don't count."
                )
            else:
                st.caption("First heard in this period")
                show_list(
                    data["artist"],
                    data["first_day"].map(lambda value: f"since {value:%b %Y}"),
                    data["plays"],
                    "{:,} plays",
                    self.colors.music,
                )
                self.behind("new_artists", data)

    def behind(self, query: str, data: pd.DataFrame) -> None:
        """The query and the numbers behind a section, if the switch is on."""
        if not self.show_sql:
            return
        sql, table = st.tabs(["SQL", "Data"])
        sql.code(load_sql(query), language="sql", height=320)
        dates = {
            column: st.column_config.DateColumn(format="YYYY-MM-DD")
            for column in data.select_dtypes("datetime")
        }
        table.dataframe(data, hide_index=True, column_config=dates, height=320)


def show_about(about: pd.Series) -> None:
    with st.expander("About this data"):
        st.markdown(
            f"""
- **{about["records_in_files"]:,}** records in Spotify's files
- **{about["repeated_records"]:,}** were repeats or covered by both exports, and were removed
- **{about["nameless_records"]:,}** have no song name and are not counted
- **{hours(about["spoken_hours"])}** of podcasts and audiobooks are left out
- A play counts from 30 seconds, like on Spotify. Hours include shorter plays too.
- A day runs from 5 am to 5 am, so 1 am on Saturday still belongs to Friday night.
- Times are local. Records without a country use {settings.HOME_TIMEZONE}.
"""
        )


# --- small helpers ---------------------------------------------------------


def draw(chart, description: str) -> None:
    st.altair_chart(chart, width="stretch", theme=None, alt=description)


def show_list(names, details, values, unit: str, color: str, full: float | None = None) -> None:
    """A ranked list with a bar under each row. `full` is the value that fills a bar."""
    full = full or max(values)
    details = [""] * len(names) if details is None else details
    rows = "".join(
        f'<li><span class="name" title="{escape(name)}">{escape(name)}'
        f' <span class="detail">{escape(detail)}</span></span>'
        f"<span>{unit.format(value)}</span>"
        f'<span class="bar"><i style="width:{value / full:.1%};background:{color}"></i>'
        "</span></li>"
        for name, detail, value in zip(names, details, values, strict=True)
    )
    st.html(f'<div class="list"><ol>{rows}</ol></div>')


main()
