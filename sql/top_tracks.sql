-- Your top songs. Grouped by name, not by Spotify's track ID, because the same
-- song gets a new ID on every single, album and deluxe edition.
SELECT
    track,
    artist,
    sum(hours_played) AS hours,
    count(*) FILTER (is_play) AS plays
FROM music
WHERE play_date BETWEEN $start AND $end
GROUP BY track, artist
ORDER BY CASE $rank_by WHEN 'plays' THEN plays ELSE hours END DESC, track, artist
LIMIT 10;
