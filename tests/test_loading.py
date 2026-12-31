"""Reading and cleaning: every quirk here exists in real exports."""

import json
import zipfile
from datetime import date, datetime

import pytest

from dashboard.database import build_database, run_query
from dashboard.load import ExportError, load_exports

from .conftest import account, extended

AUDIO = "Streaming_History_Audio_2025_0"
MUSIC = "StreamingHistory_music_0"


def rows(db, columns="*"):
    return db.execute(f"SELECT {columns} FROM plays ORDER BY started_at").fetchall()


def test_times_are_local_start_times(load):
    # Ends 22:30 UTC after 200 s, so it started 22:26:40 UTC. Berlin is +2 in summer.
    db = load(**{AUDIO: [extended("2025-07-01T22:30:00Z")]})
    assert rows(db, "started_at, play_hour, is_late_night, night_of") == [
        (datetime(2025, 7, 2, 0, 26, 40), 0, True, date(2025, 7, 1))
    ]


def test_country_decides_the_clock(load):
    moment = "2025-01-10T12:10:00Z"
    db = load(
        **{
            AUDIO: [
                extended(moment, track="a", conn_country="DE"),
                extended(moment, track="b", conn_country="TR"),
                extended(moment, track="c", conn_country="ZZ"),  # unknown: home clock
            ]
        }
    )
    hours = dict(rows(db, "track, play_hour"))
    assert hours == {"a": 13, "b": 15, "c": 13}


def test_winter_and_summer_time(load):
    db = load(**{AUDIO: [extended("2025-01-15T12:30:00Z", 0), extended("2025-07-15T12:30:00Z", 0)]})
    assert rows(db, "play_hour") == [(13,), (14,)]


@pytest.mark.parametrize("factor", [1, 1000], ids=["seconds", "milliseconds"])
def test_offline_plays_use_their_own_start_time(load, factor):
    started = 1_752_000_000  # 2025-07-08 18:40 UTC, 20:40 in Berlin
    db = load(
        **{
            AUDIO: [
                extended("2025-07-10T09:00:00Z", offline=True, offline_timestamp=started * factor)
            ]
        }
    )
    assert rows(db, "started_at") == [(datetime(2025, 7, 8, 20, 40),)]


def test_nonsense_offline_time_is_ignored(load):
    db = load(**{AUDIO: [extended("2025-07-10T09:00:00Z", 0, offline=True, offline_timestamp=0)]})
    assert rows(db, "started_at") == [(datetime(2025, 7, 10, 11, 0),)]


def test_repeated_records_count_once(load):
    record = extended("2025-07-01T12:00:00Z")
    db = load(**{AUDIO: [record, record], "Streaming_History_Audio_2025_1": [record]})
    assert len(rows(db)) == 1
    assert run_query(db, "about_data")["repeated_records"][0] == 2


def test_same_moment_different_song_is_not_a_repeat(load):
    moment = "2025-07-01T12:00:00Z"
    db = load(**{AUDIO: [extended(moment, track="a"), extended(moment, track="b")]})
    assert len(rows(db)) == 2


def test_account_data_only_fills_the_gaps(load):
    db = load(
        **{
            AUDIO: [extended("2025-03-01T12:00:30Z"), extended("2025-05-01T12:00:30Z")],
            MUSIC: [
                account("2025-02-01 12:00", track="before"),
                account("2025-03-01 12:00", track="Song"),  # the first one again
                account("2025-05-02 12:00", track="after"),
            ],
        }
    )
    assert rows(db, "source, track") == [
        ("account", "before"),
        ("extended", "Song"),
        ("extended", "Song"),
        ("account", "after"),
    ]


def test_account_data_alone(load):
    db = load(**{MUSIC: [account("2025-07-01 22:30", 0)]})
    assert rows(db, "started_at, is_skip") == [(datetime(2025, 7, 2, 0, 30), None)]
    assert not run_query(db, "about_data")["has_skips"][0]


def test_podcasts_and_nameless_records_are_not_music(load):
    db = load(
        **{
            AUDIO: [
                extended("2025-07-01T10:00:00Z"),
                extended("2025-07-01T11:00:00Z", 3_600_000, None, None, episode_name="Folge 1"),
                extended("2025-07-01T12:00:00Z", 5_000, None, None),
            ],
            "StreamingHistory_podcast_0": [
                {
                    "endTime": "2025-01-01 10:00",
                    "podcastName": "Show",
                    "episodeName": "Folge 2",
                    "msPlayed": 1_800_000,
                }
            ],
        }
    )
    about = run_query(db, "about_data").iloc[0]
    assert (about["music_records"], about["nameless_records"]) == (1, 1)
    assert about["spoken_hours"] == pytest.approx(1.5)


def test_skip_means_the_next_button(load):
    db = load(
        **{
            AUDIO: [
                extended("2025-07-01T10:00:00Z", reason_end="fwdbtn", skipped=None),
                extended("2025-07-01T11:00:00Z", reason_end="endplay", skipped=True),
                extended("2025-07-01T12:00:00Z", reason_end="trackdone"),
            ]
        }
    )
    assert rows(db, "is_skip") == [(True,), (False,), (False,)]


def test_private_fields_never_reach_the_database(load):
    db = load(**{AUDIO: [extended("2025-07-01T10:00:00Z")]})
    for table in ("raw", "plays"):
        text = str(db.execute(f"SELECT * FROM {table}").df().to_dict())
        assert "192.0.2.77" not in text and "someone" not in text


def test_zip_with_everything_around_it(tmp_path):
    with zipfile.ZipFile(tmp_path / "my_spotify_data.zip", "w") as archive:
        archive.writestr(f"MyData/{AUDIO}.json", json.dumps([extended("2025-07-01T10:00:00Z")]))
        archive.writestr("MyData/Userdata.json", json.dumps({"email": "x@example.com"}))
        archive.writestr(f"__MACOSX/MyData/._{AUDIO}.json", b"\x00\x05\x16\x07")
        archive.writestr("MyData/ReadMeFirst.pdf", b"%PDF")
    assert len(load_exports(tmp_path)) == 1


def test_old_file_names_and_special_characters(load):
    db = load(endsong_0=[extended("2019-07-01T10:00:00Z", track="Şımarık Çiçek", artist="Kadıköy")])
    assert rows(db, "artist, track") == [("Kadıköy", "Şımarık Çiçek")]


def test_broken_files_give_a_clear_message(load):
    with pytest.raises(ExportError, match="not valid JSON"):
        load(**{AUDIO: '[{"ts": "2025-'})


def test_broken_zip_gives_a_clear_message(tmp_path):
    (tmp_path / "my_spotify_data.zip").write_bytes(b"PK\x03\x04 half a download")
    with pytest.raises(ExportError, match="not a complete zip"):
        build_database(tmp_path)


def test_empty_folder_is_not_an_error(tmp_path):
    about = run_query(build_database(tmp_path), "about_data").iloc[0]
    assert about["records_in_files"] == 0 and about["music_records"] == 0
