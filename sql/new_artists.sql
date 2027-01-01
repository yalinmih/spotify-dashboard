-- Artists you first heard in this period and came back to: ten plays or more so far.
-- The first 90 days of data are left out: at the start, everyone is "new".
SELECT
    artist,
    min(day) AS first_day,
    count(*) AS plays
FROM music
WHERE is_play
GROUP BY artist
HAVING first_day BETWEEN $start AND $end
   AND first_day > (SELECT min(day) + 90 FROM music)
   AND plays >= 10
ORDER BY plays DESC, artist
LIMIT 6;
