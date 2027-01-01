"""The sample data, a second opinion on the numbers, and the page itself."""

import json
import re
import tomllib
import zipfile
from collections import Counter
from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

from dashboard import charts, settings
from dashboard.database import build_database, run_query
from dashboard.sample import LATE_PHASES, make_records, write_sample_export
from dashboard.text import span

from .conftest import account, extended

ALL_TIME = {"start": date(2024, 1, 1), "end": date(2026, 11, 30)}


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sample")
    write_sample_export(folder)
    return folder


def test_sample_is_always_the_same():
    assert make_records(seed=1) == make_records(seed=1)


def test_numbers_agree_with_plain_python(sample):
    """Count again from the raw JSON without any SQL."""
    records = {}
    with zipfile.ZipFile(sample / "sample_export.zip") as archive:
        for name in archive.namelist():
            for r in json.loads(archive.read(name)):
                if r["master_metadata_track_name"]:
                    records[r["ts"], r["ms_played"], r["spotify_track_uri"]] = r
    hours, plays = Counter(), Counter()
    for r in records.values():
        artist = r["master_metadata_album_artist_name"]
        hours[artist] += r["ms_played"] / 3_600_000
        plays[artist] += r["ms_played"] >= 30_000

    db = build_database(sample)
    summary = run_query(db, "summary", **ALL_TIME).iloc[0]
    assert summary["hours"] == pytest.approx(sum(hours.values()))
    assert summary["plays"] == sum(plays.values())
    assert summary["artists"] == sum(count > 0 for count in plays.values())

    top = run_query(db, "top_artists", rank_by="hours", **ALL_TIME)
    assert top["artist"].tolist() == [name for name, _ in hours.most_common(10)]
    assert top["hours"].tolist() == pytest.approx([value for _, value in hours.most_common(10)])

    monthly = run_query(db, "timeline", grain="month", **ALL_TIME)
    both = monthly["day_hours"].sum() + monthly["night_hours"].sum()
    assert both == pytest.approx(summary["hours"])


def test_the_hidden_late_phases_are_found(sample):
    phases = run_query(build_database(sample), "late_night_phases", **ALL_TIME)
    found = [(row.first_day.date(), row.last_day.date()) for row in phases.itertuples()]
    assert len(found) == len(LATE_PHASES)
    for (start, end), (first_day, last_day) in zip(LATE_PHASES, found, strict=True):
        assert first_day <= start and end <= last_day


# --- the page ---------------------------------------------------------------


def test_every_tooltip_has_data_behind_it(sample):
    """A tooltip for a missing column doesn't fail, it just says "undefined".

    And no chart brings its own colors: those stay behind when the theme changes.
    """
    db = build_database(sample)
    drawn = {
        "timeline": charts.timeline(run_query(db, "timeline", grain="week", **ALL_TIME), "week"),
        "artist_eras": charts.artist_eras(
            run_query(db, "artist_eras", grain="month", **ALL_TIME), "month"
        ),
        "week_rhythm": charts.week_rhythm(run_query(db, "week_rhythm", **ALL_TIME)),
        "late_nights": charts.late_nights(run_query(db, "late_night_weeks", **ALL_TIME)),
    }
    for name, chart in drawn.items():
        spec = chart.to_dict()
        assert not re.search("#[0-9a-f]{6}", json.dumps(spec)), name
        columns = {column for rows in spec["datasets"].values() for column in rows[0]}
        for layer in spec["layer"]:
            for tooltip in layer["encoding"].get("tooltip", []):
                assert tooltip["field"] in columns, name


def test_artist_hills_never_overlap(sample):
    data = run_query(build_database(sample), "artist_eras", grain="month", **ALL_TIME)
    spec = charts.artist_eras(data, "month").to_dict()
    rows = [row for rows in spec["datasets"].values() for row in rows]
    assert all(row["base"] <= row["top"] < row["next"] for row in rows)


def test_both_themes_have_all_colors():
    config = tomllib.loads((settings.ROOT / ".streamlit" / "config.toml").read_text())
    light, dark = config["theme"]["light"], config["theme"]["dark"]
    assert light.keys() == dark.keys()
    for theme in (light, dark):
        assert len(theme["chartCategoricalColors"]) == len(charts.COLOR_NAMES)
        assert len(theme["chartSequentialColors"]) == len(theme["chartDivergingColors"]) == 10


def lists(page):
    return [block.proto.body for block in page.get("html") if "<ol>" in block.proto.body]


@pytest.fixture
def open_page(monkeypatch, sample):
    def _open(raw_folder):
        monkeypatch.setattr(settings, "RAW_DATA", raw_folder)
        monkeypatch.setattr(settings, "SAMPLE_DATA", sample)
        page = AppTest.from_file(str(settings.ROOT / "app.py"), default_timeout=60).run()
        assert not page.exception
        return page

    return _open


def test_page_with_every_period(open_page, tmp_path):
    page = open_page(tmp_path)
    assert any("Sample data" in caption.value for caption in page.caption)
    for period in page.selectbox[0].options:
        page.selectbox[0].set_value(period).run()
        assert not page.exception, period
        assert "Artist eras" in [header.value for header in page.header], period


def test_page_ranked_by_plays(open_page, tmp_path):
    page = open_page(tmp_path)
    assert " h</span>" in lists(page)[0]
    page.button_group[0].set_value("Plays").run()
    assert not page.exception
    assert " plays</span>" in lists(page)[0]


def test_page_with_custom_dates(open_page, tmp_path):
    page = open_page(tmp_path)
    page.selectbox[0].set_value("Custom").run()
    page.date_input[0].set_value((date(2026, 9, 1), date(2026, 9, 20))).run()
    assert not page.exception
    assert page.title[0].value.startswith("26 hours")
    assert "Artist eras" not in [header.value for header in page.header]  # too short for eras
    # Halfway through picking there is only a start date
    page.date_input[0].set_value((date(2026, 7, 1),)).run()
    assert not page.exception
    assert "end date" in page.info[0].value


def test_page_with_account_data(open_page, tmp_path):
    records = [account(f"2025-{month:02d}-03 20:15", track="<b>$5</b>") for month in range(1, 13)]
    (tmp_path / "StreamingHistory_music_0.json").write_text(json.dumps(records))
    page = open_page(tmp_path)
    assert not any("Sample data" in caption.value for caption in page.caption)
    assert any("what you skipped" in caption.value for caption in page.caption)
    assert "&lt;b&gt;$5&lt;/b&gt;" in lists(page)[1]  # names are text, never HTML


def test_page_with_a_single_play(open_page, tmp_path):
    path = tmp_path / "Streaming_History_Audio_2025_0.json"
    path.write_text(json.dumps([extended("2025-07-01T10:00:00Z")]))
    assert open_page(tmp_path).metric[0].value == "1"


def test_page_notices_new_files(open_page, tmp_path):
    path = tmp_path / "Streaming_History_Audio_2025_0.json"
    path.write_text(json.dumps([extended("2025-07-01T10:00:00Z")]))
    page = open_page(tmp_path)
    more = [extended("2025-07-02T10:00:00Z"), extended("2025-07-03T10:00:00Z")]
    (tmp_path / "Streaming_History_Audio_2025_1.json").write_text(json.dumps(more))
    assert page.run().metric[0].value == "3"


@pytest.mark.parametrize(
    ("content", "message"),
    [("[{", "not valid JSON"), ("[]", "no songs"), ('[{"a": 1}]', "format")],
)
def test_page_explains_bad_files(open_page, tmp_path, content, message):
    (tmp_path / "Streaming_History_Audio_2025_0.json").write_text(content)
    assert message in open_page(tmp_path).error[0].value


@pytest.mark.parametrize(
    ("first", "last", "expected"),
    [
        (date(2024, 2, 5), date(2024, 2, 25), "5 to 25 February 2024"),
        (date(2024, 7, 15), date(2024, 8, 11), "15 July to 11 August 2024"),
        (date(2024, 12, 30), date(2025, 1, 12), "30 December 2024 to 12 January 2025"),
        (date(2024, 2, 5), date(2024, 2, 5), "5 February 2024"),
    ],
)
def test_dates_read_naturally(first, last, expected):
    assert span(first, last) == expected
