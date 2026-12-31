-- The artists you gave the most time to.
SELECT
    artist,
    sum(hours_played) AS hours,
    count(*) FILTER (is_play) AS plays,
    count(DISTINCT track) FILTER (is_play) AS songs
FROM music
WHERE play_date BETWEEN $start AND $end
GROUP BY artist
ORDER BY CASE $rank_by WHEN 'plays' THEN plays ELSE hours END DESC, artist
LIMIT 10;
