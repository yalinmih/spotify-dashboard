"""Makes a fake Spotify export, so the dashboard works before your data arrives.

The file has the same format as a real "Extended streaming history", including
its quirks: records without a name, repeated records, offline plays that are
logged hours later. Artists and songs are invented. The same seed always gives
the same data.
"""

from __future__ import annotations

import json
import math
import random
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

FIRST_DAY = date(2024, 1, 1)
LAST_DAY = date(2026, 11, 30)

# name, how popular (1-10), when the era peaks (days from the start), how long it lasts
ARTISTS = [
    ("Mavi Kaset", 9, 90, 120), ("Nachtbus 40", 8, 330, 110),
    ("Paper Tramway", 8, 560, 130), ("Kadıköy Static", 10, 800, 150),
    ("Isar Drift", 7, 1010, 110), ("Glass Orchard Club", 6, 200, 160),
    ("Tuesday Astronaut", 7, 700, 100), ("Limon Gece", 6, 450, 90),
    ("Velour Antenna", 5, 940, 120), ("Kleine Wolken", 5, 60, 200),
    ("Cobalt Picnic", 5, 620, 220), ("Radyo Martı", 6, 240, 100),
    ("Soft Escalator", 4, 380, 260), ("Hinterhof FM", 4, 860, 200),
    ("Northbound Lemonade", 4, 150, 180), ("Yarın Belki", 5, 980, 140),
    ("Dial-Up Garden", 3, 500, 300), ("Copper Weather", 3, 750, 300),
    ("Halbmond Kiosk", 3, 280, 250), ("Slow Elevator Pitch", 3, 900, 250),
    ("Pamuk Robot", 3, 420, 200), ("Moss & Neon", 3, 670, 250),
    ("Saturn Laundry", 2, 120, 300), ("Fahrradkeller", 2, 580, 300),
    ("Ada Vapuru", 3, 590, 120), ("Quiet Motorway", 2, 820, 300),
    ("Plastic Meadow", 2, 1040, 200), ("Gravity Bakery", 2, 340, 300),
    ("Zwischengleis", 2, 710, 300), ("Turkuaz Oda", 2, 30, 250),
]  # fmt: skip
# Artists you hear once or twice in a playlist and never again
TAIL_STARTS = [
    "Lemon", "Concrete", "Ferry", "Analog", "Marble", "Kumru", "Orange", "Winter",
    "Beton", "Tiny", "Cardboard", "Mercury", "Poyraz", "Sleepy", "Polar", "Rooftop",
]  # fmt: skip
TAIL_ENDS = [
    "Ensemble", "Parade", "Kollektiv", "Society", "Machines", "Sokak", "Brothers", "Theory",
    "Aquarium", "Postcards", "Tapes", "Bisiklet", "Department", "Choir", "Museum", "Echo",
]  # fmt: skip
TITLE_STARTS = [
    "Midnight", "Paper", "Yellow", "Slow", "Electric", "Borrowed", "Silver", "Second",
    "Hollow", "Golden", "Broken", "Quiet", "Early", "Distant", "Velvet", "Plastic",
]  # fmt: skip
TITLE_ENDS = [
    "Harbour", "Signals", "Balcony", "Weather", "Platform", "Letters", "Summer", "Engine",
    "Windows", "Satellite", "Kitchen", "Orbit", "Umbrella", "Garden", "Staircase", "Coast",
]  # fmt: skip

# Periods with a lot of listening after midnight (exams, mostly)
LATE_PHASES = [
    (date(2024, 2, 5), date(2024, 2, 25)), (date(2024, 7, 15), date(2024, 8, 4)),
    (date(2025, 2, 3), date(2025, 3, 2)), (date(2025, 10, 6), date(2025, 10, 26)),
    (date(2026, 7, 13), date(2026, 8, 9)),
]  # fmt: skip
# Trips to Türkiye: a different country code and a different clock
TRIPS = [
    (date(2024, 8, 10), date(2024, 9, 8)), (date(2024, 12, 21), date(2025, 1, 5)),
    (date(2025, 8, 9), date(2025, 9, 14)), (date(2025, 12, 20), date(2026, 1, 4)),
    (date(2026, 8, 15), date(2026, 9, 10)),
]  # fmt: skip
PODCASTS = [("Büyük Harf", "Bölüm"), ("Feierabend Science", "Folge"), ("Small Print", "Episode")]


def write_sample_export(folder: Path, seed: int = 40) -> Path:
    """Write the fake export as a zip, split by year like the real one."""
    folder.mkdir(parents=True, exist_ok=True)
    by_year: dict[str, list[dict]] = {}
    for record in make_records(seed):
        by_year.setdefault(record["ts"][:4], []).append(record)

    target = folder / "sample_export.zip"
    unfinished = target.with_suffix(".part")
    with zipfile.ZipFile(unfinished, "w", zipfile.ZIP_DEFLATED) as archive:
        for index, (year, records) in enumerate(sorted(by_year.items())):
            name = f"Spotify Extended Streaming History/Streaming_History_Audio_{year}_{index}.json"
            archive.writestr(name, json.dumps(records, ensure_ascii=False, indent=1))
    unfinished.replace(target)
    return target


def make_records(seed: int = 40) -> list[dict]:
    rng = random.Random(seed)
    catalogue = _make_catalogue(rng)
    obsessions = _pick_obsessions(rng, catalogue)
    records: list[dict] = []

    for offset in range((LAST_DAY - FIRST_DAY).days + 1):
        day = FIRST_DAY + timedelta(days=offset)
        away = _is_within(day, TRIPS)
        country, zone = ("TR", "Europe/Istanbul") if away else ("DE", "Europe/Berlin")
        on_repeat = [song for song, start, end in obsessions if start <= day <= end]
        weights = [_popularity(artist, offset) for artist in ARTISTS]

        for hour, minutes in _sessions(rng, day, away):
            clock = datetime(day.year, day.month, day.day, tzinfo=ZoneInfo(zone)) + timedelta(
                hours=hour, minutes=rng.randrange(50)
            )
            now = clock.astimezone(UTC)
            end = now + timedelta(minutes=minutes)
            offline = rng.random() < 0.03
            session: list[dict] = []
            while now < end:
                record, now = _play(rng, now, country, catalogue, weights, on_repeat)
                session.append(record)
            if offline:
                _log_later(session, now + timedelta(hours=rng.randint(1, 6)))
            records.extend(session)

    records.extend(rng.sample(records, k=len(records) // 300))  # repeated records
    return sorted(records, key=lambda record: record["ts"])


def _make_catalogue(rng: random.Random) -> list[list[dict]]:
    catalogue = []
    for artist, popularity, *_ in ARTISTS:
        titles = {
            f"{rng.choice(TITLE_STARTS)} {rng.choice(TITLE_ENDS)}"
            for _ in range(8 + 2 * popularity)
        }
        catalogue.append(
            [
                {
                    "artist": artist,
                    "track": title,
                    "album": f"{artist} {'I' * (1 + number // 8)}",
                    "uri": f"spotify:track:sample{len(catalogue):02d}{number:03d}",
                    "ms": rng.randint(150, 270) * 1000,
                }
                for number, title in enumerate(rng.sample(sorted(titles), k=len(titles)))
            ]
        )
    return catalogue


def _pick_obsessions(rng: random.Random, catalogue: list[list[dict]]) -> list[tuple]:
    """Every few weeks, one song goes on repeat for a week or two."""
    obsessions = []
    offset = 20
    while offset < (LAST_DAY - FIRST_DAY).days - 20:
        weights = [_popularity(artist, offset) for artist in ARTISTS]
        song = rng.choice(rng.choices(catalogue, weights)[0])
        start = FIRST_DAY + timedelta(days=offset)
        obsessions.append((song, start, start + timedelta(days=rng.randint(6, 13))))
        offset += rng.randint(25, 60)
    return obsessions


def _popularity(artist: tuple, offset: int) -> float:
    _, weight, peak, width = artist
    if offset < peak - 1.6 * width:
        return 0.0  # not discovered yet
    return weight * (0.12 + math.exp(-(((offset - peak) / width) ** 2)))


def _sessions(rng: random.Random, day: date, away: bool) -> list[tuple[int, int]]:
    """When music is on today: (hour, minutes). Hours past 24 are after midnight."""
    weekend = day.weekday() >= 5
    if rng.random() < 0.05:
        return []
    sessions = []
    if not weekend and not away and rng.random() < 0.8:
        sessions += [(8, rng.randint(15, 35)), (17, rng.randint(15, 40))]
    if rng.random() < (0.4 if weekend or away else 0.55):
        sessions.append((rng.choice([11, 13, 14, 15]), rng.randint(25, 90)))
    if rng.random() < 0.6:
        sessions.append((rng.choice([19, 20, 21, 22]), rng.randint(20, 80)))
    if _is_within(day, LATE_PHASES):
        if rng.random() < 0.8:
            sessions.append((24 + rng.choice([0, 0, 1, 2]), rng.randint(50, 130)))
    elif rng.random() < (0.3 if day.weekday() in (4, 5) else 0.07):
        sessions.append((24 + rng.choice([0, 1]), rng.randint(20, 60)))
    return sessions


def _play(rng, now, country, catalogue, weights, on_repeat) -> tuple[dict, datetime]:
    if rng.random() < 0.012:
        show, word = rng.choice(PODCASTS)
        ms = rng.randint(8, 40) * 60_000
        episode = {"episode_name": f"{word} {rng.randint(1, 90)}", "episode_show_name": show}
        return _record(now, ms, country, "trackdone", **episode), now + _ms(ms)

    if on_repeat and rng.random() < 0.09:
        song = rng.choice(on_repeat)
        skip_chance = 0.02
    elif rng.random() < 0.02:
        song = {
            "artist": f"{rng.choice(TAIL_STARTS)} {rng.choice(TAIL_ENDS)}",
            "track": f"{rng.choice(TITLE_STARTS)} {rng.choice(TITLE_ENDS)}",
            "album": "Singles",
            "uri": f"spotify:track:tail{rng.randrange(10**6):06d}",
            "ms": rng.randint(150, 270) * 1000,
        }
        skip_chance = 0.3
    else:
        songs = rng.choices(catalogue, weights)[0]
        song = songs[min(int(rng.expovariate(4 / len(songs))), len(songs) - 1)]
        # Some songs are just never the right one
        skip_chance = 0.6 if song["uri"].endswith("5") else 0.14

    skipped = rng.random() < skip_chance
    ms = rng.randint(1_500, 70_000) if skipped else song["ms"]
    names = {
        "master_metadata_track_name": song["track"],
        "master_metadata_album_artist_name": song["artist"],
        "master_metadata_album_album_name": song["album"],
        "spotify_track_uri": song["uri"],
    }
    if rng.random() < 0.006:
        names = {}  # real exports have nameless records too
    reason = "fwdbtn" if skipped else "trackdone"
    return _record(now, ms, country, reason, skipped=skipped, **names), now + _ms(ms + 800)


def _record(start: datetime, ms: int, country: str, reason_end: str, **known) -> dict:
    return {
        "ts": _timestamp(start + _ms(ms)),
        "username": "sample-user",
        "platform": "ios",
        "ms_played": ms,
        "conn_country": country,
        "ip_addr": "192.0.2.1",
        "master_metadata_track_name": None,
        "master_metadata_album_artist_name": None,
        "master_metadata_album_album_name": None,
        "spotify_track_uri": None,
        "episode_name": None,
        "episode_show_name": None,
        "spotify_episode_uri": None,
        "audiobook_title": None,
        "reason_start": "trackdone",
        "reason_end": reason_end,
        "shuffle": True,
        "skipped": False,
        "offline": False,
        "offline_timestamp": int(start.timestamp()),
        "incognito_mode": False,
        **known,
    }


def _log_later(session: list[dict], online_again: datetime) -> None:
    for record in session:
        record["ts"] = _timestamp(online_again)
        record["offline"] = True


def _is_within(day: date, periods: list[tuple[date, date]]) -> bool:
    return any(start <= day <= end for start, end in periods)


def _ms(milliseconds: int) -> timedelta:
    return timedelta(milliseconds=milliseconds)


def _timestamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


if __name__ == "__main__":
    from .settings import SAMPLE_DATA

    print(f"Wrote {write_sample_export(SAMPLE_DATA)}")
