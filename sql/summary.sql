-- The headline numbers.
WITH
selected AS (
    SELECT * FROM music WHERE play_date BETWEEN $start AND $end
),

-- Longest run of days in a row with at least one play. Within a run, the date
-- and the row number both go up by one, so their difference stays the same.
days AS (
    SELECT DISTINCT play_date FROM selected WHERE is_play
),
runs AS (
    SELECT play_date, play_date - row_number() OVER (ORDER BY play_date)::INTEGER AS run
    FROM days
),
streaks AS (
    SELECT count(*) AS length FROM runs GROUP BY run
)

SELECT
    coalesce(sum(hours_played), 0) AS hours,
    count(*) FILTER (is_play) AS plays,
    count(DISTINCT artist) FILTER (is_play) AS artists,
    count(DISTINCT (artist, track)) FILTER (is_play) AS songs,
    sum(hours_played) FILTER (is_late_night) / nullif(sum(hours_played), 0) AS late_night_share,
    avg(is_skip::INTEGER) AS skip_rate,
    coalesce((SELECT max(length) FROM streaks), 0) AS longest_streak
FROM selected;
