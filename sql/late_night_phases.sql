-- One row per late-night phase, with the artist who soundtracked it.
WITH
weekly AS (
    {{ late_night_weeks }}
),
phases AS (
    SELECT
        phase,
        min(week) AS first_day,
        max(week) + 6 AS last_day,
        count(*) AS weeks,
        sum(night_hours) AS night_hours,
        sum(night_hours) / sum(hours) AS night_share
    FROM weekly
    WHERE phase IS NOT NULL
    GROUP BY phase
),
artists AS (
    SELECT phase, artist, sum(hours_played) AS artist_hours
    FROM phases
    JOIN music ON night_of BETWEEN first_day AND last_day
    WHERE is_late_night
    GROUP BY ALL
),
favourites AS (
    SELECT phase, arg_max(artist, artist_hours) AS top_artist
    FROM artists
    GROUP BY phase
)
SELECT first_day, last_day, weeks, night_hours, night_share, top_artist
FROM phases
JOIN favourites USING (phase)
ORDER BY first_day;
