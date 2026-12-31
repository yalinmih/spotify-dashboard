-- Songs you had on repeat: the most plays within any seven days.
WITH
daily AS (
    SELECT artist, track, play_date, count(*) AS plays
    FROM music
    WHERE is_play AND play_date BETWEEN $start AND $end
    GROUP BY ALL
),
rolling AS (
    SELECT
        artist,
        track,
        play_date AS last_day,
        sum(plays) OVER (
            PARTITION BY artist, track
            ORDER BY play_date
            RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW
        ) AS plays_in_week,
        sum(plays) OVER (PARTITION BY artist, track) AS all_plays
    FROM daily
)
SELECT
    track,
    artist,
    last_day - 6 AS first_day,
    last_day,
    plays_in_week::INTEGER AS plays_in_week,
    all_plays::INTEGER AS all_plays
FROM rolling
-- Keep only the best week of each song
QUALIFY row_number() OVER (
    PARTITION BY artist, track ORDER BY plays_in_week DESC, last_day
) = 1
ORDER BY plays_in_week DESC, track, artist
LIMIT 8;
