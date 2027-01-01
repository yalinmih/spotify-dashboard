-- Songs that keep coming up and get skipped at least half the time.
SELECT
    track,
    artist,
    count(*) AS times_started,
    avg(is_skip::INTEGER) AS skip_rate
FROM music
WHERE day BETWEEN $start AND $end
  AND is_skip IS NOT NULL
GROUP BY track, artist
HAVING times_started >= 10 AND skip_rate >= 0.5
ORDER BY skip_rate DESC, times_started DESC, track, artist
LIMIT 6;
