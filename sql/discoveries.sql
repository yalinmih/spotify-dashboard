-- Artists heard for the first time, and how many of them you came back to.
-- The first 90 days of data are left out: at the start, everything is "new".
WITH
first_plays AS (
    SELECT artist, min(play_date) AS discovered_on, count(*) AS plays
    FROM music
    WHERE is_play
    GROUP BY artist
),
range AS (
    SELECT greatest($start::DATE, min(play_date) + 91) AS first_day FROM music
),
periods AS (
    SELECT unnest(generate_series(
        date_trunc($grain, first_day)::TIMESTAMP,
        $end::DATE::TIMESTAMP,
        CASE $grain
            WHEN 'week' THEN INTERVAL 7 DAY
            WHEN 'month' THEN INTERVAL 1 MONTH
            ELSE INTERVAL 3 MONTH
        END
    ))::DATE AS period
    FROM range
    WHERE first_day <= $end
),
found AS (
    SELECT date_trunc($grain, discovered_on)::DATE AS period, artist, plays
    FROM first_plays
    CROSS JOIN range
    WHERE discovered_on BETWEEN first_day AND $end
)
SELECT
    period,
    count(*) FILTER (plays >= 10) AS stayed,
    count(*) FILTER (plays < 10) AS passed_by,
    arg_max(artist, plays) AS best_find
FROM periods
LEFT JOIN found USING (period)
GROUP BY period
ORDER BY period;
