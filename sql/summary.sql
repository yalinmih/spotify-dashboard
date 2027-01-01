-- The headline numbers.
WITH
selected AS (
    SELECT * FROM music WHERE day BETWEEN $start AND $end
),

-- Longest run of days in a row with at least one play. Within a run, the date
-- and the row number both go up by one, so their difference stays the same.
days AS (
    SELECT DISTINCT day FROM selected WHERE is_play
),
runs AS (
    SELECT day - row_number() OVER (ORDER BY day)::INTEGER AS run FROM days
),
streaks AS (
    SELECT count(*) AS length FROM runs GROUP BY run
)

SELECT
    coalesce(sum(hours_played), 0) AS hours,
    count(*) FILTER (is_play) AS plays,
    count(DISTINCT artist) FILTER (is_play) AS artists,
    coalesce((SELECT max(length) FROM streaks), 0) AS longest_streak,
    coalesce(sum(hours_played) FILTER (is_late_night) / nullif(sum(hours_played), 0), 0)
        AS late_night_share
FROM selected;
