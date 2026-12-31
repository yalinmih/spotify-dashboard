-- When did each of your top artists have their moment?
WITH
selected AS (
    SELECT *, date_trunc($grain, play_date)::DATE AS period
    FROM music
    WHERE play_date BETWEEN $start AND $end
),
top_artists AS (
    SELECT artist
    FROM selected
    GROUP BY artist
    ORDER BY sum(hours_played) DESC, artist
    LIMIT 12
),
artist_periods AS (
    SELECT artist, period, sum(hours_played) AS hours
    FROM selected
    GROUP BY ALL
),
ranked AS (
    SELECT
        *,
        rank() OVER (PARTITION BY period ORDER BY hours DESC) AS place,
        -- The peak decides the order of the rows, earliest era first
        arg_max(period, hours) OVER (PARTITION BY artist) AS peak
    FROM artist_periods
)
SELECT artist, period, hours, place, peak
FROM ranked
SEMI JOIN top_artists USING (artist)
ORDER BY peak, artist, period;
