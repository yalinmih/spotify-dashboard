"""Step 3: turn query results into charts."""

from __future__ import annotations

from dataclasses import dataclass

import altair as alt
import pandas as pd

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
COLUMN = {"orient": "vertical", "cornerRadiusTopLeft": 3, "cornerRadiusTopRight": 3}


@dataclass(frozen=True)
class Colors:
    """Green is listening, violet is listening after midnight. Always."""

    surface: str
    text: str
    muted: str
    grid: str
    axis: str
    context: str
    music: str
    night: str
    ramp: tuple[str, ...]


LIGHT = Colors(
    surface="#ffffff", text="#191919", muted="#666666", grid="#e7e7e7", axis="#c2c2c2",
    context="#c9c9c5", music="#008a17", night="#6a4ce2",
    ramp=("#eef5ec", "#b9dfb8", "#7cc37e", "#36a044", "#00761a", "#004d12"),
)  # fmt: skip
DARK = Colors(
    surface="#191919", text="#efefef", muted="#9c9c9c", grid="#303030", axis="#474747",
    context="#565656", music="#0aac23", night="#9887ef",
    ramp=("#1f2a20", "#1c4a24", "#17702a", "#149a30", "#4cc45a", "#a5eba8"),
)  # fmt: skip


def listening_over_time(data: pd.DataFrame, colors: Colors, grain: str) -> alt.Chart:
    data = _with_bar_edges(data, grain)
    bars = (
        alt.Chart(data)
        .mark_bar(color=colors.music, **COLUMN)
        .encode(
            x=_time_axis("bar_start", data, grain),
            x2="bar_end",
            y=alt.Y("hours:Q", title="Hours", axis=alt.Axis(tickCount=4)),
            y2=alt.datum(0),
            tooltip=[
                _period_tooltip(grain),
                alt.Tooltip("hours:Q", title="Hours", format=",.1f"),
                alt.Tooltip("plays:Q", title="Plays", format=","),
            ],
        )
    )
    return _style(bars, colors, height=240)


def ranking(data: pd.DataFrame, colors: Colors, name: str, rank_by: str) -> alt.Chart:
    """Horizontal bars with the value at the tip, for artists or songs."""
    data = data.assign(label=_unique_labels(data, name))
    number_format = ",.0f" if rank_by == "plays" or data[rank_by].max() >= 20 else ",.1f"
    longest = max(float(data[rank_by].max()), 0.01)  # leaves room for the value at the tip
    base = alt.Chart(data).encode(
        y=alt.Y("label:N", sort=data["label"].tolist(), title=None, axis=_name_axis(colors)),
        x=alt.X(f"{rank_by}:Q", axis=None, scale=alt.Scale(domain=[0, longest * 1.12])),
        tooltip=[
            *([alt.Tooltip("track:N", title="Song")] if name == "track" else []),
            alt.Tooltip("artist:N", title="Artist"),
            alt.Tooltip("hours:Q", title="Hours", format=",.1f"),
            alt.Tooltip("plays:Q", title="Plays", format=","),
        ],
    )
    bars = base.mark_bar(color=colors.music, size=16, cornerRadiusEnd=4)
    values = base.mark_text(align="left", dx=6, color=colors.muted, fontSize=12).encode(
        text=alt.Text(f"{rank_by}:Q", format=number_format)
    )
    return _style(bars + values, colors, height=alt.Step(30))


def artist_eras(data: pd.DataFrame, colors: Colors, grain: str) -> alt.Chart:
    """One row per artist, one column per period. Dots mark the number one."""
    data = _with_bar_edges(data, grain, gap=0.04)
    order = data["artist"].drop_duplicates().tolist()  # the query sorted them by peak
    rows = alt.Y("artist:N", sort=order, title=None, axis=_name_axis(colors))
    tooltip = [
        alt.Tooltip("artist:N", title="Artist"),
        _period_tooltip(grain),
        alt.Tooltip("hours:Q", title="Hours", format=",.1f"),
        alt.Tooltip("place:Q", title="Rank"),
    ]
    cells = (
        alt.Chart(data)
        .mark_bar(cornerRadius=2, height=alt.RelativeBandSize(0.88))
        .encode(
            x=_time_axis("bar_start", data, grain),
            x2="bar_end",
            y=rows,
            color=alt.Color("hours:Q", title="Hours", scale=_ramp(colors), legend=_legend()),
            tooltip=tooltip,
        )
    )
    winners = (
        alt.Chart(data[data["place"] == 1])
        .mark_circle(size=44, color=colors.surface, opacity=1, stroke=colors.text, strokeWidth=1)
        .encode(x="middle:T", y=rows, tooltip=tooltip)
    )
    return _style(cells + winners, colors, height=alt.Step(28))


def week_rhythm(data: pd.DataFrame, colors: Colors) -> alt.Chart:
    data = data.assign(
        day=data["weekday"].map(lambda number: WEEKDAYS[number - 1]),
        time=data["play_hour"].map(lambda hour: f"{hour:02d}:00-{hour:02d}:59"),
    )
    cells = (
        alt.Chart(data)
        .mark_rect(cornerRadius=3, stroke=colors.surface, strokeWidth=2)
        .encode(
            x=alt.X(
                "play_hour:O",
                title="Hour of the day",
                axis=alt.Axis(
                    values=list(range(0, 24, 3)),
                    labelExpr="(datum.value < 10 ? '0' : '') + datum.value + ':00'",
                    labelAngle=0,
                    domain=False,
                ),
            ),
            y=alt.Y("day:N", sort=WEEKDAYS, title=None, axis=_name_axis(colors)),
            color=alt.Color(
                "minutes_per_day:Q", title="Minutes", scale=_ramp(colors), legend=_legend()
            ),
            tooltip=[
                alt.Tooltip("day:N", title="Day"),
                alt.Tooltip("time:N", title="Time"),
                alt.Tooltip("minutes_per_day:Q", title="Average minutes", format=".1f"),
            ],
        )
    )
    return _style(cells, colors, height=alt.Step(30))


def late_nights(data: pd.DataFrame, colors: Colors) -> alt.Chart:
    data = _with_bar_edges(data, "week")
    data["in_phase"] = data["phase"].notna()
    usual = float(data["usual_share"].iloc[0])
    bars = (
        alt.Chart(data)
        .mark_bar(orient="vertical", cornerRadiusTopLeft=2, cornerRadiusTopRight=2)
        .encode(
            x=_time_axis("bar_start", data, "week"),
            x2="bar_end",
            y=alt.Y(
                "night_share:Q",
                title="Share after midnight",
                axis=alt.Axis(format=".0%", tickCount=4),
            ),
            y2=alt.datum(0),
            color=alt.condition(
                "datum.in_phase", alt.value(colors.night), alt.value(colors.context)
            ),
            tooltip=[
                alt.Tooltip("week:T", title="Week of", format="%d %b %Y"),
                alt.Tooltip("night_share:Q", title="After midnight", format=".0%"),
                alt.Tooltip("night_hours:Q", title="Hours after midnight", format=".1f"),
                alt.Tooltip("hours:Q", title="Hours in total", format=".1f"),
            ],
        )
    )
    reference = pd.DataFrame({"share": [usual], "label": [f"Usual week:\n{usual:.0%}"]})
    line = (
        alt.Chart(reference)
        .mark_rule(color=colors.muted, strokeDash=[6, 4], strokeWidth=1.5)
        .encode(y="share:Q")
    )
    label = (
        alt.Chart(reference)
        .mark_text(
            align="left",
            baseline="middle",
            dx=6,
            dy=-7,
            lineBreak="\n",
            color=colors.text,
            fontSize=12,
        )
        .encode(y="share:Q", x=alt.value("width"), text="label:N")
    )
    return _style(bars + line + label, colors, height=240)


def discoveries(data: pd.DataFrame, colors: Colors, grain: str) -> alt.Chart:
    kinds = {"stayed": "You came back (10+ plays)", "passed_by": "Passed by"}
    # The grey part sits on top of the green one, so it starts where green ends.
    data = _with_bar_edges(data, grain)
    stayed = data.assign(kind=kinds["stayed"], count=data["stayed"], bottom=0, top=data["stayed"])
    passed_by = data.assign(
        kind=kinds["passed_by"],
        count=data["passed_by"],
        bottom=data["stayed"],
        top=data["stayed"] + data["passed_by"],
    )
    stacked = pd.concat([stayed, passed_by]).query("count > 0")
    bars = (
        alt.Chart(stacked)
        .mark_bar(orient="vertical", stroke=colors.surface, strokeWidth=1)
        .encode(
            x=_time_axis("bar_start", data, grain),
            x2="bar_end",
            y=alt.Y("top:Q", title="New artists", axis=alt.Axis(tickCount=4, tickMinStep=1)),
            y2="bottom:Q",
            color=alt.Color(
                "kind:N",
                title=None,
                scale=alt.Scale(domain=list(kinds.values()), range=[colors.music, colors.context]),
                legend=alt.Legend(orient="top", symbolType="square", labelLimit=240),
            ),
            tooltip=[
                _period_tooltip(grain),
                alt.Tooltip("kind:N", title="Kind"),
                alt.Tooltip("count:Q", title="Artists"),
                alt.Tooltip("best_find:N", title="Best find"),
            ],
        )
    )
    return _style(bars, colors, height=240)


# --- helpers ---------------------------------------------------------------


def _with_bar_edges(data: pd.DataFrame, grain: str, gap: float | None = None) -> pd.DataFrame:
    """Each bar covers its real period on the time axis, minus a gap."""
    offset = {
        "week": pd.DateOffset(days=7),
        "month": pd.DateOffset(months=1),
        "quarter": pd.DateOffset(months=3),
    }[grain]
    start = pd.to_datetime(data["period"] if "period" in data else data["week"])
    length = (start + offset) - start
    if gap is None:  # few bars would turn into big blocks, so they get more air
        count = (start.max() - start.min()) / length.median() + 1
        gap = 0.14 if count > 24 else 0.3 if count > 13 else 0.5 if count > 5 else 0.7
    return data.assign(
        bar_start=start + length * gap / 2,
        middle=start + length / 2,
        bar_end=start + length * (1 - gap / 2),
    )


def _unique_labels(data: pd.DataFrame, name: str) -> pd.Series:
    """Two songs can share a title; add the artist where that happens."""
    labels = (
        data[name].str.slice(0, 32).where(data[name].str.len() <= 32, data[name].str[:31] + "…")
    )
    if name == "track":
        clash = labels.duplicated(keep=False)
        labels = labels.where(~clash, labels + " · " + data["artist"].str.slice(0, 18))
    # Still the same after all that? An invisible character keeps the rows apart.
    return labels + labels.groupby(labels).cumcount().map(lambda count: "\u200b" * count)


def _time_axis(field: str, data: pd.DataFrame, grain: str) -> alt.X:
    """Labels sit under the middle of their bar, with the year below January."""
    middles = data["middle"].drop_duplicates().sort_values()
    days = (middles.max() - middles.min()).days
    if grain == "week" and days <= 130:
        ticks = middles.iloc[:: 1 + len(middles) // 10]
        label = "timeFormat(datum.value - 3 * 86400000, '%-d %b')"  # the Monday
    else:
        if grain == "week":  # many thin bars: label the months instead
            middles = pd.Series(pd.date_range(middles.min(), middles.max(), freq="MS"))
        step = 1 if days <= 400 else 3 if days <= 1200 else 12
        ticks = middles[(middles.dt.month - 1) % step == 0]
        name = "%b" if step < 12 else "%Y"
        year = "'%Y'" if step < 12 else "''"
        label = (
            f"month(datum.value) == 0 || datum.index == 0"
            f" ? [timeFormat(datum.value, '{name}'), timeFormat(datum.value, {year})]"
            f" : timeFormat(datum.value, '{name}')"
        )
    axis = alt.Axis(
        values=[_vega_date(tick) for tick in ticks],
        labelExpr=label,
        labelOverlap="greedy",
        labelPadding=6,
        grid=False,
        ticks=False,
    )
    # Fixed ends, so a lone bar stays where it belongs instead of filling the chart
    ends = [_vega_date(data["bar_start"].min()), _vega_date(data["bar_end"].max())]
    return alt.X(f"{field}:T", title=None, axis=axis, scale=alt.Scale(domain=ends))


def _vega_date(moment: pd.Timestamp) -> alt.DateTime:
    return alt.DateTime(year=moment.year, month=moment.month, date=moment.day, hours=moment.hour)


def _name_axis(colors: Colors) -> alt.Axis:
    return alt.Axis(
        domain=False, ticks=False, labelLimit=220, labelPadding=10, labelColor=colors.text
    )


def _period_tooltip(grain: str) -> alt.Tooltip:
    if grain == "week":
        return alt.Tooltip("period:T", title="Week of", format="%d %b %Y")
    if grain == "quarter":
        return alt.Tooltip("period:T", title="Quarter starting", format="%b %Y")
    return alt.Tooltip("period:T", title="Month", format="%B %Y")


def _ramp(colors: Colors) -> alt.Scale:
    return alt.Scale(range=list(colors.ramp), interpolate="lab", domainMin=0)


def _legend() -> alt.Legend:
    return alt.Legend(orient="top", gradientLength=140, gradientThickness=8, tickCount=3)


def _style(chart: alt.Chart, colors: Colors, height) -> alt.Chart:
    return (
        chart.properties(
            height=height,
            background="transparent",
            autosize=alt.AutoSizeParams(type="fit-x", contains="padding"),
        )
        .configure(font="'Source Sans', sans-serif")  # the font Streamlit uses
        .configure_text(font="'Source Sans', sans-serif")
        .configure_view(stroke=None)
        .configure_axis(
            labelColor=colors.muted,
            titleColor=colors.muted,
            titleFontWeight="normal",
            gridColor=colors.grid,
            domainColor=colors.axis,
            tickColor=colors.axis,
            labelFontSize=12,
            titleFontSize=12,
        )
        .configure_legend(
            labelColor=colors.muted,
            titleColor=colors.muted,
            titleFontWeight="normal",
            labelFontSize=12,
            titleFontSize=12,
        )
    )
