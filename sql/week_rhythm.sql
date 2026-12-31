-- Average minutes of music for every hour of the week.
WITH
calendar AS (
    SELECT isodow(day) AS weekday, count(*) AS days
    FROM (SELECT unnest(generate_series($start::DATE, $end::DATE, INTERVAL 1 DAY)) AS day)
    GROUP BY weekday
),
hours AS (
    SELECT unnest(range(24)) AS play_hour
),
listening AS (
    SELECT isodow(play_date) AS weekday, play_hour, sum(ms_played) / 60000.0 AS minutes
    FROM music
    WHERE play_date BETWEEN $start AND $end
    GROUP BY ALL
)
SELECT weekday, play_hour, coalesce(minutes, 0) / days AS minutes_per_day
FROM calendar
CROSS JOIN hours
LEFT JOIN listening USING (weekday, play_hour)
ORDER BY weekday, play_hour;
