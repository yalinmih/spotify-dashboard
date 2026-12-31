-- Turns the raw export into one clean row per play.
CREATE OR REPLACE TABLE plays AS
WITH
-- 1. The same record can appear twice, for example when the zip and the
--    unzipped folder are both there. Keep one of each.
deduplicated AS (
    SELECT *
    FROM raw
    QUALIFY row_number() OVER (
        PARTITION BY source, ended_at, ms_played, artist, track, track_uri, episode, audiobook
    ) = 1
),

-- 2. If both exports are present, the extended one wins and the account data
--    only fills in the time it doesn't cover. Account data is cut to the minute,
--    so the start of the range has to be as well.
extended_range AS (
    SELECT date_trunc('minute', min(ended_at)) AS first_play, max(ended_at) AS last_play
    FROM raw
    WHERE source = 'extended'
),
combined AS (
    SELECT deduplicated.*
    FROM deduplicated
    CROSS JOIN extended_range
    WHERE source = 'extended'
       OR first_play IS NULL
       OR ended_at < first_play
       OR ended_at > last_play
),

-- 3. Spotify logs when a play ENDED. Offline plays are logged later still, when
--    the phone is back online, but they carry their own start time. Older files
--    store that one in seconds, newer ones sometimes in milliseconds.
offline_times AS (
    SELECT
        *,
        make_timestamp(
            CASE
                WHEN offline_timestamp > 100000000000 THEN offline_timestamp * 1000
                ELSE offline_timestamp * 1000000
            END
        ) AS offline_started_at
    FROM combined
),
started AS (
    SELECT
        *,
        CASE
            WHEN offline
             AND offline_started_at BETWEEN ended_at - INTERVAL 31 DAY AND ended_at
                THEN offline_started_at
            ELSE ended_at - to_milliseconds(ms_played)
        END AS started_at_utc
    FROM offline_times
),

-- 4. Convert UTC to the clock on the wall where the song was played.
localized AS (
    SELECT
        started.*,
        timezone(
            coalesce(country_timezones.timezone, $home_timezone),
            timezone('UTC', started_at_utc)
        ) AS started_at
    FROM started
    LEFT JOIN country_timezones USING (country)
)

SELECT
    source,
    CASE
        WHEN audiobook IS NOT NULL THEN 'audiobook'
        WHEN episode IS NOT NULL THEN 'podcast'
        WHEN track IS NOT NULL AND artist IS NOT NULL THEN 'music'
        ELSE 'unknown'
    END AS kind,
    artist,
    track,
    country,
    started_at,
    started_at::DATE AS play_date,
    -- 01:30 on Saturday still belongs to Friday night
    (started_at - to_hours($night_ends_at::INTEGER))::DATE AS night_of,
    hour(started_at) AS play_hour,
    hour(started_at) < $night_ends_at AS is_late_night,
    ms_played,
    ms_played / 3600000.0 AS hours_played,
    ms_played >= $min_play_ms AS is_play,
    -- "Skipped" means the next button was pressed. NULL: the export doesn't say.
    CASE
        WHEN reason_end IS NOT NULL THEN reason_end = 'fwdbtn'
        ELSE skipped
    END AS is_skip
FROM localized;
