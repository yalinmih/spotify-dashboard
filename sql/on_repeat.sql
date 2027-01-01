-- Songs you had on repeat: the most plays within any seven days.
WITH
daily AS (
    SELECT artist, track, day, count(*) AS plays
    FROM music
    WHERE is_play AND day BETWEEN $start AND $end
    GROUP BY ALL
),
rolling AS (
    SELECT
        artist,
        track,
        day AS last_day,
        sum(plays) OVER (
            PARTITION BY artist, track
            ORDER BY day
            RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW
        )::INTEGER AS plays_in_week
    FROM daily
)
SELECT track, artist, last_day, plays_in_week
FROM rolling
-- Keep only the best week of each song
QUALIFY row_number() OVER (
    PARTITION BY artist, track ORDER BY plays_in_week DESC, last_day
) = 1
ORDER BY plays_in_week DESC, track, artist
LIMIT 6;
