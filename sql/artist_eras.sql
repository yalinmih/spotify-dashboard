-- When did each of your ten top artists have their moment?
WITH
selected AS (
    SELECT artist, date_trunc($grain, day)::DATE AS period, hours_played
    FROM music
    WHERE day BETWEEN $start AND $end
),
top_artists AS (
    SELECT artist
    FROM selected
    GROUP BY artist
    ORDER BY sum(hours_played) DESC, artist
    LIMIT 10
),
periods AS (
    SELECT DISTINCT date_trunc($grain, unnest(generate_series(
        $start::DATE, $end::DATE, INTERVAL 1 DAY
    )))::DATE AS period
),
-- Every artist gets a row for every period, so that silence shows as zero
hours AS (
    SELECT artist, period, coalesce(sum(hours_played), 0) AS hours
    FROM top_artists
    CROSS JOIN periods
    LEFT JOIN selected USING (artist, period)
    GROUP BY artist, period
)
SELECT
    artist,
    period,
    hours,
    -- The best period decides the order of the rows, earliest era first
    arg_max(period, hours) OVER (PARTITION BY artist) AS peak
FROM hours
ORDER BY peak, artist, period;
