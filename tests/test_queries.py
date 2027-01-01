"""The questions: small examples where the right answer is easy to work out by hand."""

from datetime import date, datetime, timedelta

import pytest

from dashboard.database import run_query

from .conftest import extended

AUDIO = "Streaming_History_Audio_2025_0"
YEAR = {"start": date(2025, 1, 1), "end": date(2025, 12, 31)}
HOUR = 3_600_000


def play(day, hour=12, ms=180_000, **other):
    """A play that starts at this hour in Berlin, in winter (UTC+1)."""
    end = datetime(day.year, day.month, day.day, hour) - timedelta(hours=1)
    end += timedelta(milliseconds=ms)
    return extended(end.strftime("%Y-%m-%dT%H:%M:%SZ"), ms, **other)


def days(first, count):
    return [first + timedelta(days=number) for number in range(count)]


def test_summary(load):
    records = [
        play(date(2025, 1, 1), ms=HOUR, artist="A", track="x"),
        play(date(2025, 1, 2), hour=1, ms=HOUR, artist="A", track="y"),
        play(date(2025, 1, 3), ms=29_000, artist="B", track="z"),  # too short for a play
        play(date(2025, 1, 5), ms=30_000, artist="C", track="x"),  # just long enough
    ]
    summary = run_query(load(**{AUDIO: records}), "summary", **YEAR).iloc[0]
    assert summary["plays"] == 3
    assert summary["artists"] == 2
    assert summary["hours"] == pytest.approx(2 + 59 / 3600)
    assert summary["late_night_share"] == pytest.approx(1 / (2 + 59 / 3600))
    assert summary["longest_streak"] == 1  # 1 am on the 2nd still counts as the 1st


def test_streak_over_a_new_year(load):
    records = [play(day) for day in days(date(2024, 12, 28), 10) + days(date(2025, 1, 20), 4)]
    db = load(**{AUDIO: records})
    everything = {"start": date(2024, 1, 1), "end": date(2025, 12, 31)}
    assert run_query(db, "summary", **everything)["longest_streak"][0] == 10


def test_period_without_music(load):
    db = load(**{AUDIO: [play(date(2025, 1, 1))]})
    quiet = {"start": date(2025, 6, 1), "end": date(2025, 6, 30)}
    summary = run_query(db, "summary", **quiet).iloc[0]
    assert (summary["hours"], summary["plays"], summary["longest_streak"]) == (0, 0, 0)
    days = run_query(db, "timeline", grain="day", **quiet)
    assert len(days) == 30 and days["day_hours"].sum() == 0


def test_months_without_music_are_shown_as_zero(load):
    db = load(**{AUDIO: [play(date(2025, 1, 5), ms=HOUR), play(date(2025, 3, 5), ms=2 * HOUR)]})
    data = run_query(db, "timeline", grain="month", **YEAR)
    assert data["day_hours"].tolist() == pytest.approx([1, 0, 2] + [0] * 9)


def test_timeline_splits_at_midnight_and_5_am(load):
    saturday = date(2025, 1, 11)
    records = [play(saturday, hour=h, ms=HOUR, track=str(h)) for h in (1, 4, 5, 23)]
    data = run_query(load(**{AUDIO: records}), "timeline", grain="day", **YEAR).set_index("period")
    # 1 am and 4 am still belong to Friday night, 5 am starts Saturday
    assert data.loc["2025-01-10"].tolist() == pytest.approx([0, 2])
    assert data.loc["2025-01-11"].tolist() == pytest.approx([2, 0])


def test_ranking_by_hours_and_by_plays(load):
    long_one = [play(date(2025, 1, 1), ms=HOUR, artist="Long")]
    many = [play(day, artist="Many") for day in days(date(2025, 1, 2), 5)]
    db = load(**{AUDIO: long_one + many})
    assert run_query(db, "top_artists", rank_by="hours", **YEAR)["artist"][0] == "Long"
    assert run_query(db, "top_artists", rank_by="plays", **YEAR)["artist"][0] == "Many"


def test_same_song_on_two_albums_is_one_song(load):
    records = [
        play(date(2025, 1, 1), track="Hit", spotify_track_uri="spotify:track:single"),
        play(date(2025, 1, 2), track="Hit", spotify_track_uri="spotify:track:album"),
    ]
    data = run_query(load(**{AUDIO: records}), "top_tracks", rank_by="plays", **YEAR)
    assert data["plays"].tolist() == [2]


def test_same_title_by_two_artists_is_two_songs(load):
    records = [play(date(2025, 1, d), track="Hit", artist=a) for d, a in ((1, "A"), (2, "B"))]
    data = run_query(load(**{AUDIO: records}), "top_tracks", rank_by="plays", **YEAR)
    assert data["artist"].tolist() == ["A", "B"]


def test_week_rhythm_is_an_average(load):
    # 2025-01-06 and 2025-01-13 are Mondays; one hour on one of them is 30 min on average
    db = load(**{AUDIO: [play(date(2025, 1, 6), hour=9, ms=HOUR)]})
    two_weeks = {"start": date(2025, 1, 6), "end": date(2025, 1, 19)}
    data = run_query(db, "week_rhythm", **two_weeks)
    assert len(data) == 7 * 24
    monday_nine = data[(data["weekday"] == 1) & (data["play_hour"] == 9)]
    assert monday_nine["minutes_per_day"].item() == pytest.approx(30)
    assert data["minutes_per_day"].sum() == pytest.approx(30)


def late_night_history(late_weeks, weeks=12):
    """An hour every afternoon; in late weeks also an hour at 1 am. Starts on a Monday."""
    records = []
    for number, day in enumerate(days(date(2025, 1, 6), 7 * weeks)):
        records.append(play(day, hour=15, ms=HOUR, artist="Day"))
        if number // 7 in late_weeks:
            records.append(play(day + timedelta(days=1), hour=1, ms=HOUR, artist="Night"))
    return records


def test_late_night_phase(load):
    db = load(**{AUDIO: late_night_history(late_weeks={3, 4, 5, 9})})
    period = {"start": date(2025, 1, 6), "end": date(2025, 3, 30)}
    phases = run_query(db, "late_night_phases", **period)
    # Weeks 3 to 5 are a phase. Week 9 stands alone, so it isn't.
    assert len(phases) == 1
    phase = phases.iloc[0]
    assert phase["first_day"].date() == date(2025, 1, 27)
    assert phase["last_day"].date() == date(2025, 2, 16)
    assert phase["weeks"] == 3
    assert phase["night_hours"] == pytest.approx(21)
    assert phase["night_share"] == pytest.approx(0.5)
    assert phase["top_artist"] == "Night"


def test_two_phases_stay_apart(load):
    db = load(**{AUDIO: late_night_history(late_weeks={1, 2, 4, 5})})
    period = {"start": date(2025, 1, 6), "end": date(2025, 3, 30)}
    assert run_query(db, "late_night_phases", **period)["weeks"].tolist() == [2, 2]


def test_on_repeat_counts_any_seven_days(load):
    repeat = [play(day, track="Loop", hour=h) for day in days(date(2025, 1, 4), 7) for h in (9, 10)]
    outside = [play(date(2025, 1, 11), track="Loop"), play(date(2025, 5, 1), track="Loop")]
    data = run_query(load(**{AUDIO: repeat + outside}), "on_repeat", **YEAR).iloc[0]
    assert data["plays_in_week"] == 14
    assert data["last_day"].date() == date(2025, 1, 10)


def test_new_artists(load):
    records = [play(date(2025, 1, 1), artist="Always known")]
    records += [play(date(2025, 2, 1), artist="Too early to tell")]
    records += [play(day, artist="New") for day in days(date(2025, 6, 1), 10)]
    records += [play(date(2026, 2, 1), artist="New")]  # later plays count too
    records += [play(date(2025, 6, 9), artist=name) for name in ("Heard once", "Always known")]
    data = run_query(load(**{AUDIO: records}), "new_artists", **YEAR)
    assert data["artist"].tolist() == ["New"]
    assert data["plays"].tolist() == [11]


def test_skips_need_ten_starts(load):
    often = [play(d, track="Often", reason_end="fwdbtn") for d in days(date(2025, 1, 1), 9)]
    often.append(play(date(2025, 1, 10), track="Often"))
    rarely = [play(d, track="Rarely", reason_end="fwdbtn") for d in days(date(2025, 1, 1), 9)]
    liked = [play(d, track="Liked") for d in days(date(2025, 1, 1), 20)]
    data = run_query(load(**{AUDIO: often + rarely + liked}), "often_skipped", **YEAR)
    assert data["track"].tolist() == ["Often"]
    assert data["skip_rate"][0] == pytest.approx(0.9)


def test_artist_eras_are_ordered_by_peak(load):
    records = [play(date(2025, 2, 1), ms=HOUR, artist="Winter")]
    records += [play(date(2025, 11, 1), ms=2 * HOUR, artist="Autumn")]
    records += [play(date(2025, 2, 2), artist="Autumn")]
    data = run_query(load(**{AUDIO: records}), "artist_eras", grain="month", **YEAR)
    assert data["artist"].drop_duplicates().tolist() == ["Winter", "Autumn"]
    assert len(data) == 2 * 12  # silent months are there too
    assert data["hours"].sum() == pytest.approx(3.05)


def test_zooming_in_does_not_make_a_phase_disappear(load):
    db = load(**{AUDIO: late_night_history(late_weeks={3, 4, 5})})
    only_the_phase = {"start": date(2025, 1, 27), "end": date(2025, 2, 16)}
    weeks = run_query(db, "late_night_weeks", **only_the_phase)
    assert len(weeks) == 3 and weeks["phase"].notna().all()
    assert run_query(db, "late_night_phases", **only_the_phase)["weeks"].tolist() == [3]


def test_one_play_after_midnight_on_a_monday(load):
    # It belongs to Sunday, and so to the week before
    db = load(**{AUDIO: [play(date(2025, 1, 6), hour=1)]})
    sunday = date(2025, 1, 5)
    assert run_query(db, "about_data")["first_day"][0].date() == sunday
    weeks = run_query(db, "late_night_weeks", start=sunday, end=sunday)
    assert weeks["week"][0].date() == date(2024, 12, 30)
