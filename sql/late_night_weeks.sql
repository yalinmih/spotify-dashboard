-- How much of each week's listening happened after midnight, and which weeks
-- form a "phase"? A phase is two or more weeks in a row in which the share is
-- at least double your usual (median) week, with an hour or more after midnight.
--
-- "Usual" is measured over your whole history, so that a phase stays a phase
-- when you zoom in on it. The period is only applied at the very end.
WITH
weeks AS (
    SELECT unnest(generate_series(
        date_trunc('week', min(night_of))::TIMESTAMP,
        date_trunc('week', max(play_date))::TIMESTAMP,
        INTERVAL 7 DAY
    ))::DATE AS week
    FROM music
),
listening AS (
    SELECT
        date_trunc('week', night_of)::DATE AS week,
        sum(hours_played) AS hours,
        coalesce(sum(hours_played) FILTER (is_late_night), 0) AS night_hours
    FROM music
    GROUP BY ALL
),
shares AS (
    SELECT
        week,
        coalesce(hours, 0) AS hours,
        coalesce(night_hours, 0) AS night_hours,
        coalesce(night_hours / nullif(hours, 0), 0) AS night_share
    FROM weeks
    LEFT JOIN listening USING (week)
),
compared AS (
    SELECT *, (SELECT median(night_share) FROM shares WHERE hours > 0) AS usual_share
    FROM shares
),
flagged AS (
    SELECT *, night_hours >= 1 AND night_share >= 2 * usual_share AS is_late
    FROM compared
),
-- Neighbouring late weeks share a run number: the overall row number and the
-- row number among late weeks go up together until a normal week interrupts.
runs AS (
    SELECT
        *,
        row_number() OVER (ORDER BY week)
            - row_number() OVER (PARTITION BY is_late ORDER BY week) AS run
    FROM flagged
),
measured AS (
    SELECT *, count(*) OVER (PARTITION BY is_late, run) AS run_length
    FROM runs
)
SELECT
    week,
    hours,
    night_hours,
    night_share,
    usual_share,
    CASE WHEN is_late AND run_length >= 2 THEN run END AS phase
FROM measured
WHERE week BETWEEN date_trunc('week', $start::DATE) AND $end
ORDER BY week
