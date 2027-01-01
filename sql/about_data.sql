-- What was in the files, and what happened to it?
SELECT
    (SELECT count(*) FROM raw) AS records_in_files,
    (SELECT count(*) FROM raw) - count(*) AS repeated_records,
    count(*) FILTER (kind = 'music') AS music_records,
    count(*) FILTER (kind = 'unknown') AS nameless_records,
    coalesce(sum(hours_played) FILTER (kind IN ('podcast', 'audiobook')), 0) AS spoken_hours,
    min(day) FILTER (kind = 'music') AS first_day,
    max(day) FILTER (kind = 'music') AS last_day,
    coalesce(bool_or(is_skip IS NOT NULL), false) AS has_skips
FROM plays;
