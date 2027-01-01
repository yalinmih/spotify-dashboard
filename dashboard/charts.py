"""Step 3: turn query results into charts.

Green is listening before midnight, violet is listening after midnight. Always.
"""

import json
from dataclasses import dataclass

import altair as alt
import pandas as pd

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HOURS = [*range(5, 24), *range(5)]  # a day starts at 5 am
FONT = "Familjen Grotesk, sans-serif"


@dataclass(frozen=True)
class Colors:
    surface: str
    text: str
    muted: str
    grid: str
    quiet: str  # marks that are only there for comparison
    music: str
    night: str
    music_ramp: tuple[str, ...]
    night_ramp: tuple[str, ...]


LIGHT = Colors(
    surface="#faf9fc", text="#211a34", muted="#6a6679", grid="#e5e3eb", quiet="#cbc9d4",
    music="#018c3f", night="#7144df",
    music_ramp=("#eeedf2", "#b4e2bc", "#6fc884", "#07a44c", "#007834", "#004e1f"),
    night_ramp=("#eeedf2", "#d3cefe", "#b0a2fe", "#8a70ec", "#6647c0", "#422b83"),
)  # fmt: skip
DARK = Colors(
    surface="#17132a", text="#efedf6", muted="#a5a1b6", grid="#322f46", quiet="#55526a",
    music="#1bb255", night="#a787f6",
    music_ramp=("#211d36", "#174825", "#067132", "#089d49", "#47c86e", "#a8ebb5"),
    night_ramp=("#211d36", "#3d3564", "#5e4da1", "#846ce0", "#aa9afe", "#d6d2fd"),
)  # fmt: skip


def timeline(data: pd.DataFrame, colors: Colors, grain: str) -> alt.Chart:
    """Your history as a sound wave: up is before midnight, down is after."""
    data = _with_middle(data, grain).assign(below=-data["night_hours"])
    base = alt.Chart(data).encode(x=_time_axis(data))
    hours = alt.Axis(labelExpr="abs(datum.value) + ' h'", tickCount=4)
    up = base.mark_bar(size=_bar_width(data), color=colors.music, cornerRadiusEnd=2).encode(
        y=alt.Y("day_hours:Q", title=None, axis=hours), y2=alt.datum(0)
    )
    down = base.mark_bar(size=_bar_width(data), color=colors.night, cornerRadiusEnd=2).encode(
        y="below:Q", y2=alt.datum(0)
    )
    hover = _hover_columns(
        base,
        data,
        colors,
        [
            _period_tooltip(grain),
            alt.Tooltip("day_hours:Q", title="Hours before midnight", format=".1f"),
            alt.Tooltip("night_hours:Q", title="Hours after midnight", format=".1f"),
        ],
    )
    return _style(up + down + hover, colors, height=260)


def artist_eras(data: pd.DataFrame, colors: Colors, grain: str) -> alt.Chart:
    """One hill per artist, all on the same scale, sorted by when they peaked.

    Each artist has a row of height 1. The highest hill fills 0.9 of it, so none overlap.
    """
    artists = data["artist"].drop_duplicates().tolist()
    data = _with_middle(data, grain)
    data["base"] = len(artists) - 1 - data["artist"].map(artists.index)
    data["top"] = data["base"] + 0.9 * data["hours"] / max(data["hours"].max(), 0.01)
    data["next"] = data["base"] + 1

    names = alt.Axis(
        values=list(range(len(artists))),
        labelExpr=f"{json.dumps(artists[::-1])}[datum.value]",
        labelColor=colors.text,
        labelBaseline="alphabetic",
        labelLimit=150,
        labelPadding=12,
        labelFontSize=13,
        grid=False,
    )
    rows = alt.Scale(domain=[0, len(artists)], nice=False)
    base = alt.Chart(data).encode(x=_time_axis(data), detail="artist:N")
    # Points sit in the middle of a month; these two carry the hills on to the edges
    first = data[data["start"] == data["start"].min()]
    last = data[data["start"] == data["start"].max()]
    edges = [first.assign(middle=first["start"]), data, last.assign(middle=last["end"])]
    hills = base.properties(data=pd.concat(edges)).mark_area(
        interpolate="monotone", color=colors.music
    )
    hills = hills.encode(y=alt.Y("top:Q", title=None, scale=rows, axis=names), y2="base:Q")
    ground = alt.Chart(data).mark_rule(color=colors.music, opacity=0.5).encode(y="base:Q")
    hovered = alt.selection_point(on="pointerover", clear="pointerout")
    hover = (
        base.mark_bar(size=_bar_width(data, fill=1), color=colors.text)
        .encode(
            y="base:Q",
            y2="next:Q",
            opacity=alt.condition(hovered, alt.value(0.12), alt.value(0), empty=False),
            tooltip=[
                alt.Tooltip("artist:N", title="Artist"),
                _period_tooltip(grain),
                alt.Tooltip("hours:Q", title="Hours", format=".1f"),
            ],
        )
        .add_params(hovered)
    )
    return _style(hills + ground + hover, colors, height=30 + 56 * len(artists))


def week_rhythm(data: pd.DataFrame, colors: Colors) -> alt.Chart:
    weekday = data["weekday"].map(lambda number: WEEKDAYS[number - 1])
    data = data.assign(
        weekday=weekday,
        day=weekday.where(data["play_hour"] >= 5, weekday + " night"),
        time=data["play_hour"].map(lambda hour: f"{hour:02d}:00 to {hour:02d}:59"),
    )
    clock = {
        6: "6 am",
        9: "9 am",
        12: "noon",
        15: "3 pm",
        18: "6 pm",
        21: "9 pm",
        0: "midnight",
        3: "3 am",
    }
    shade = {"title": None, "legend": None}
    scale = {"domain": [0, max(data["minutes_per_day"].max(), 0.01)], "interpolate": "lab"}

    def cells(hours: str, ramp: tuple[str, ...]) -> alt.Chart:
        return (
            alt.Chart(data)
            .transform_filter(f"datum.play_hour {hours}")
            .mark_rect(cornerRadius=4, stroke=colors.surface, strokeWidth=3)
            .encode(
                x=alt.X(
                    "play_hour:O",
                    sort=HOURS,
                    title=None,
                    axis=alt.Axis(
                        values=list(clock),
                        labelExpr=f"{json.dumps(clock)}[datum.value]",
                        labelAngle=0,
                        labelOverlap=True,
                        ticks=False,
                        domain=False,
                    ),
                ),
                y=alt.Y(
                    "weekday:N",
                    sort=WEEKDAYS,
                    title=None,
                    axis=alt.Axis(labelColor=colors.text, labelFontSize=13, labelPadding=10),
                ),
                color=alt.Color(
                    "minutes_per_day:Q", scale=alt.Scale(range=list(ramp), **scale), **shade
                ),
                tooltip=[
                    alt.Tooltip("day:N", title="Day"),
                    alt.Tooltip("time:N", title="Time"),
                    alt.Tooltip("minutes_per_day:Q", title="Average minutes", format=".1f"),
                ],
            )
        )

    day, night = cells(">= 5", colors.music_ramp), cells("< 5", colors.night_ramp)
    both = (day + night).resolve_scale(color="independent")
    return _style(both, colors, height=alt.Step(34))


def late_nights(data: pd.DataFrame, colors: Colors) -> alt.Chart:
    """Share of each week after midnight. Phases in violet, the rest in grey."""
    data = _with_middle(data.rename(columns={"week": "period"}), "week")
    data["in_phase"] = data["phase"].notna()
    base = alt.Chart(data).encode(x=_time_axis(data))
    bars = base.mark_bar(size=_bar_width(data), cornerRadiusEnd=2).encode(
        y=alt.Y("night_share:Q", title=None, axis=alt.Axis(format=".0%", tickCount=3)),
        y2=alt.datum(0),
        color=alt.condition("datum.in_phase", alt.value(colors.night), alt.value(colors.quiet)),
    )
    usual = (
        alt.Chart(data.head(1))
        .mark_rule(color=colors.text, strokeDash=[2, 4], strokeWidth=1.5)
        .encode(y="usual_share:Q")
    )
    hover = _hover_columns(
        base,
        data,
        colors,
        [
            _period_tooltip("week"),
            alt.Tooltip("night_share:Q", title="After midnight", format=".0%"),
            alt.Tooltip("night_hours:Q", title="Hours after midnight", format=".1f"),
            alt.Tooltip("hours:Q", title="Hours in total", format=".1f"),
        ],
    )
    return _style(bars + usual + hover, colors, height=190)


# --- helpers ---------------------------------------------------------------


def _with_middle(data: pd.DataFrame, grain: str) -> pd.DataFrame:
    """Bars are drawn around the middle of the day, week or month they stand for."""
    length = {
        "day": pd.DateOffset(days=1),
        "week": pd.DateOffset(days=7),
        "month": pd.DateOffset(months=1),
    }[grain]
    start = pd.to_datetime(data["period"])
    end = start + length
    return data.assign(start=start, middle=start + (end - start) / 2, end=end)


def _bar_width(data: pd.DataFrame, fill: float = 0.66) -> alt.ExprRef:
    """Bars share the width of the chart, but never turn into big blocks."""
    widest = 28 if fill < 1 else 400
    return alt.ExprRef(expr=f"min({widest}, {fill} * width / {data['period'].nunique()})")


def _time_axis(data: pd.DataFrame) -> alt.X:
    first, last = data["start"].min(), data["end"].max()
    days = (last - first).days
    if days <= 70:
        ticks = pd.date_range(first, last, freq="W-MON")
        label = "timeFormat(datum.value, '%-d %b')"
    else:
        step = 1 if days <= 400 else 3 if days <= 1300 else 12
        months = pd.date_range(first, last, freq="MS")
        ticks = months[(months.month - 1) % step == 0]
        label = (
            "month(datum.value) == 0 || datum.index == 0"
            " ? [timeFormat(datum.value, '%b'), timeFormat(datum.value, '%Y')]"
            " : timeFormat(datum.value, '%b')"
        )
    return alt.X(
        "middle:T",
        title=None,
        scale=alt.Scale(domain=[_vega_date(first), _vega_date(last)]),
        axis=alt.Axis(
            values=[_vega_date(tick) for tick in ticks],
            labelExpr=label,
            labelAlign="left",
            labelOffset=-2,
            labelOverlap="parity",
            labelSeparation=8,
            grid=False,
        ),
    )


def _vega_date(moment: pd.Timestamp) -> alt.DateTime:
    return alt.DateTime(year=moment.year, month=moment.month, date=moment.day, hours=moment.hour)


def _period_tooltip(grain: str) -> alt.Tooltip:
    title, form = {
        "day": ("Day", "%a %-d %b %Y"),
        "week": ("Week of", "%-d %b %Y"),
        "month": ("Month", "%B %Y"),
    }[grain]
    return alt.Tooltip("start:T", title=title, format=form)


def _hover_columns(base: alt.Chart, data: pd.DataFrame, colors: Colors, tooltip: list) -> alt.Chart:
    """Invisible full-height columns, so that thin bars are easy to point at."""
    hovered = alt.selection_point(on="pointerover", clear="pointerout")
    return (
        base.mark_bar(size=_bar_width(data, fill=1), color=colors.text)
        .encode(
            y=alt.value(0),
            y2=alt.value("height"),
            opacity=alt.condition(hovered, alt.value(0.1), alt.value(0), empty=False),
            tooltip=tooltip,
        )
        .add_params(hovered)
    )


def _style(chart: alt.Chart, colors: Colors, height) -> alt.Chart:
    return (
        chart.properties(
            height=height,
            background="transparent",
            autosize=alt.AutoSizeParams(type="fit-x", contains="padding"),
        )
        .configure(font=FONT)
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=colors.muted,
            labelFontSize=12,
            labelPadding=8,
            gridColor=colors.grid,
            domain=False,
            ticks=False,
        )
    )
