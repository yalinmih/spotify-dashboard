-- Hours listened per week, month or quarter, including the empty ones.
WITH
periods AS (
    SELECT unnest(generate_series(
        date_trunc($grain, $start::DATE)::TIMESTAMP,
        date_trunc($grain, $end::DATE)::TIMESTAMP,
        CASE $grain
            WHEN 'week' THEN INTERVAL 7 DAY
            WHEN 'month' THEN INTERVAL 1 MONTH
            ELSE INTERVAL 3 MONTH
        END
    ))::DATE AS period
),
listening AS (
    SELECT
        date_trunc($grain, play_date)::DATE AS period,
        sum(hours_played) AS hours,
        count(*) FILTER (is_play) AS plays
    FROM music
    WHERE play_date BETWEEN $start AND $end
    GROUP BY ALL
)
SELECT period, coalesce(hours, 0) AS hours, coalesce(plays, 0) AS plays
FROM periods
LEFT JOIN listening USING (period)
ORDER BY period;
