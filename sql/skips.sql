-- Songs that keep coming up and get skipped at least half the time.
SELECT
    track,
    artist,
    count(*) AS times_started,
    count(*) FILTER (is_skip) AS times_skipped,
    avg(is_skip::INTEGER) AS skip_rate
FROM music
WHERE play_date BETWEEN $start AND $end
  AND is_skip IS NOT NULL
GROUP BY track, artist
HAVING times_started >= 10 AND skip_rate >= 0.5
ORDER BY skip_rate DESC, times_started DESC, track, artist
LIMIT 8;
