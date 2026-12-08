-- Validasi bentuk data, standardisasi nilai, dan deduplikasi sebelum enrichment.
CREATE TEMP TABLE elt_kaggle_valid AS
WITH source AS (
    SELECT raw_row, NULLIF(trim(ID), '') AS accident_id,
           upper(trim(State)) AS state_code, trim(Severity) AS raw_severity,
           trim(Start_Time) AS raw_start, trim(End_Time) AS raw_end,
           trim("Distance(mi)") AS raw_distance, trim("Temperature(F)") AS raw_temperature,
           lower(trim(Weather_Condition)) AS weather
    FROM raw_accidents
), typed AS (
    SELECT raw_row, accident_id, state_code,
           CASE WHEN raw_severity IN ('1', '2', '3', '4') THEN CAST(raw_severity AS INTEGER) END AS severity,
           replace(substr(raw_start, 1, 19), 'T', ' ') AS start_time,
           replace(substr(raw_end, 1, 19), 'T', ' ') AS end_time,
           length(raw_start) = 19 OR (substr(raw_start, 20, 1) = '.' AND length(raw_start) > 20
               AND substr(raw_start, 21) NOT GLOB '*[^0-9]*') AS start_suffix_valid,
           length(raw_end) = 19 OR (substr(raw_end, 20, 1) = '.' AND length(raw_end) > 20
               AND substr(raw_end, 21) NOT GLOB '*[^0-9]*') AS end_suffix_valid,
           CASE WHEN json_valid(raw_distance) THEN
               CASE WHEN json_type(raw_distance) IN ('real', 'integer') THEN CAST(raw_distance AS REAL) END
           END AS distance_mi,
           CASE WHEN json_valid(raw_temperature) THEN
               CASE WHEN json_type(raw_temperature) IN ('real', 'integer') THEN CAST(raw_temperature AS REAL) END
           END AS temperature_f,
           CASE
               WHEN weather IN ('', 'unknown') THEN 0
               WHEN weather LIKE '%snow%' OR weather LIKE '%sleet%' OR weather LIKE '%ice%'
                   OR weather LIKE '%wintry%' THEN 4
               WHEN weather LIKE '%rain%' OR weather LIKE '%drizzle%' OR weather LIKE '%thunder%' THEN 3
               WHEN weather LIKE '%fog%' OR weather LIKE '%mist%' OR weather LIKE '%haze%'
                   OR weather LIKE '%smoke%' THEN 5
               WHEN weather LIKE '%cloud%' OR weather LIKE '%overcast%' THEN 2
               WHEN weather LIKE '%fair%' OR weather LIKE '%clear%' THEN 1
               ELSE 6
           END AS weather_key
    FROM source
)
SELECT typed.raw_row, typed.accident_id, typed.state_code, typed.severity, typed.start_time,
       CASE WHEN end_suffix_valid AND datetime(end_time, '+0 seconds') = end_time AND end_time >= start_time
           THEN end_time END AS end_time,
       CASE WHEN distance_mi BETWEEN 0.0 AND 1.7976931348623157e308 THEN distance_mi END AS distance_mi,
       CASE WHEN temperature_f BETWEEN -100 AND 150 THEN temperature_f END AS temperature_f,
       weather_key
FROM typed JOIN ref_state USING (state_code)
WHERE accident_id IS NOT NULL AND severity IS NOT NULL AND start_suffix_valid
  AND datetime(start_time, '+0 seconds') = start_time;

CREATE TEMP TABLE elt_kaggle_unique AS
SELECT * FROM (
    SELECT *, row_number() OVER (PARTITION BY accident_id ORDER BY raw_row) AS occurrence
    FROM elt_kaggle_valid
)
WHERE occurrence = 1;

-- NHTSA menyimpan epoch milidetik dalam string /Date(...+0000)/.
-- Komponen offset hanya metadata, sehingga periode agregasi memakai tahun UTC.
CREATE TEMP TABLE elt_nhtsa_valid AS
WITH unpacked AS (
    SELECT entry.key AS raw_row, entry.value ->> '$.State' AS state_id,
           entry.value ->> '$.St_Case' AS case_id, entry.value ->> '$.Fatals' AS fatalities,
           entry.value ->> '$.CrashDate' AS raw_date
    FROM raw_nhtsa, json_each(payload, '$.Results') AS entry
    WHERE entry.type = 'object'
), extracted AS (
    SELECT *, CASE WHEN substr(raw_date, -7) GLOB '[+-][0-9][0-9][0-9][0-9])/'
        THEN substr(raw_date, 7, length(raw_date) - 13)
        ELSE substr(raw_date, 7, length(raw_date) - 8)
    END AS epoch_ms
    FROM unpacked
    WHERE substr(raw_date, 1, 6) = '/Date('
      AND substr(raw_date, -2) = ')/'
), typed AS (
    SELECT raw_row, state_id, case_id, fatalities,
           CAST(strftime('%Y', CAST(epoch_ms AS INTEGER) / 1000.0, 'unixepoch') AS INTEGER) AS crash_year
    FROM extracted
    WHERE ltrim(epoch_ms, '-') GLOB '[0-9]*' AND ltrim(epoch_ms, '-') NOT GLOB '*[^0-9]*'
      AND typeof(state_id) = 'integer' AND typeof(case_id) = 'integer' AND typeof(fatalities) = 'integer'
      AND case_id > 0 AND fatalities >= 1
)
SELECT raw_row, state_code, crash_year, case_id, fatalities
FROM typed JOIN ref_state USING (state_id)
WHERE crash_year BETWEEN 2016 AND 2100;

CREATE TEMP TABLE elt_nhtsa_unique AS
SELECT * FROM (
    SELECT *, row_number() OVER (PARTITION BY state_code, crash_year, case_id ORDER BY raw_row) AS occurrence
    FROM elt_nhtsa_valid
)
WHERE occurrence = 1;

-- Kuartil kontinu dengan interpolasi linear pada posisi (n - 1) × p.
-- Batas IQR dihitung dari nilai yang lolos rentang fisik sebelum imputasi median.
CREATE TEMP TABLE elt_limits AS
WITH observed AS (
    SELECT 'distance' AS field, distance_mi AS value FROM elt_kaggle_unique WHERE distance_mi IS NOT NULL
    UNION ALL
    SELECT 'temperature', temperature_f FROM elt_kaggle_unique WHERE temperature_f IS NOT NULL
), ranked AS (
    SELECT field, value, row_number() OVER (PARTITION BY field ORDER BY value) - 1 AS position,
           count(*) OVER (PARTITION BY field) - 1 AS last_position
    FROM observed
), probabilities(p) AS (VALUES (0.25), (0.5), (0.75)),
positions AS (
    SELECT field, value, position, last_position, p, last_position * p AS quantile_position
    FROM ranked CROSS JOIN probabilities
), endpoints AS (
    SELECT field, p, quantile_position,
           max(value) FILTER (WHERE position = CAST(quantile_position AS INTEGER)) AS low_value,
           max(value) FILTER (WHERE position = min(CAST(quantile_position AS INTEGER) + 1, last_position)) AS high_value
    FROM positions
    WHERE position IN (CAST(quantile_position AS INTEGER), min(CAST(quantile_position AS INTEGER) + 1, last_position))
    GROUP BY field, p, quantile_position
), quantiles AS (
    SELECT field, p, low_value + (high_value - low_value) * (quantile_position - CAST(quantile_position AS INTEGER)) AS q
    FROM endpoints
), quartiles AS (
    SELECT field, max(q) FILTER (WHERE p = 0.25) AS q1, max(q) FILTER (WHERE p = 0.5) AS median,
           max(q) FILTER (WHERE p = 0.75) AS q3
    FROM quantiles GROUP BY field
), fences AS (
    SELECT field, q1, median, q3, q1 - 1.5 * (q3 - q1) AS lower_bound, q3 + 1.5 * (q3 - q1) AS upper_bound
    FROM quartiles
)
SELECT coalesce(max(q1) FILTER (WHERE field = 'distance'), 0.0) AS distance_q1,
       coalesce(max(median) FILTER (WHERE field = 'distance'), 0.0) AS distance_median,
       coalesce(max(q3) FILTER (WHERE field = 'distance'), 0.0) AS distance_q3,
       coalesce(max(lower_bound) FILTER (WHERE field = 'distance'), 0.0) AS distance_lower,
       coalesce(max(upper_bound) FILTER (WHERE field = 'distance'), 0.0) AS distance_upper,
       coalesce(max(q1) FILTER (WHERE field = 'temperature'), 0.0) AS temperature_q1,
       coalesce(max(median) FILTER (WHERE field = 'temperature'), 0.0) AS temperature_median,
       coalesce(max(q3) FILTER (WHERE field = 'temperature'), 0.0) AS temperature_q3,
       coalesce(max(lower_bound) FILTER (WHERE field = 'temperature'), 0.0) AS temperature_lower,
       coalesce(max(upper_bound) FILTER (WHERE field = 'temperature'), 0.0) AS temperature_upper
FROM fences;

CREATE TEMP TABLE elt_accidents_clean AS
SELECT accident_id, state_code, severity, start_time, coalesce(end_time, start_time) AS end_time, weather_key,
       max(distance_lower, min(coalesce(distance_mi, distance_median), distance_upper)) AS distance_mi,
       max(temperature_lower, min(coalesce(temperature_f, temperature_median), temperature_upper)) AS temperature_f
FROM elt_kaggle_unique CROSS JOIN elt_limits;

INSERT INTO dim_state (state_code, state_name)
SELECT state_code, state_name FROM ref_state;

INSERT INTO dim_date (date_key, crash_date, crash_year, crash_month, weekday)
SELECT DISTINCT date(start_time), date(start_time), CAST(strftime('%Y', start_time) AS INTEGER),
       CAST(strftime('%m', start_time) AS INTEGER), (CAST(strftime('%w', start_time) AS INTEGER) + 6) % 7
FROM elt_accidents_clean;

INSERT INTO dim_weather (weather_key, weather_group)
VALUES (0, 'Unknown'), (1, 'Clear'), (2, 'Cloudy'), (3, 'Rain'), (4, 'Snow'), (5, 'Fog'), (6, 'Other');

INSERT INTO fact_accident (
    accident_id, date_key, state_code, weather_key, start_time, end_time, severity, distance_mi,
    temperature_f, duration_min, distance_norm, temperature_norm, crash_hour, is_weekend, rush_hour,
    nhtsa_fatal_cases, nhtsa_fatalities, nhtsa_fatalities_per_case
)
WITH nhtsa_context AS (
    SELECT state_code, crash_year, count(*) AS fatal_cases, sum(fatalities) AS fatalities
    FROM elt_nhtsa_unique GROUP BY state_code, crash_year
), scale AS (
    SELECT min(distance_mi) AS distance_min, max(distance_mi) - min(distance_mi) AS distance_span,
           min(temperature_f) AS temperature_min, max(temperature_f) - min(temperature_f) AS temperature_span
    FROM elt_accidents_clean
), features AS (
    SELECT *, CAST(strftime('%H', start_time) AS INTEGER) AS crash_hour,
           (unixepoch(end_time) - unixepoch(start_time)) / 60.0 AS duration_min
    FROM elt_accidents_clean
)
SELECT features.accident_id, dates.date_key, features.state_code, features.weather_key, features.start_time,
       features.end_time, features.severity, features.distance_mi, features.temperature_f, features.duration_min,
       coalesce((features.distance_mi - distance_min) / nullif(distance_span, 0), 0.0),
       coalesce((features.temperature_f - temperature_min) / nullif(temperature_span, 0), 0.0),
       features.crash_hour, dates.weekday >= 5,
       dates.weekday < 5 AND (features.crash_hour BETWEEN 7 AND 9 OR features.crash_hour BETWEEN 16 AND 18),
       context.fatal_cases, context.fatalities, 1.0 * context.fatalities / nullif(context.fatal_cases, 0)
FROM features CROSS JOIN scale
JOIN dim_date AS dates ON dates.date_key = date(features.start_time)
LEFT JOIN nhtsa_context AS context ON context.state_code = features.state_code AND context.crash_year = dates.crash_year;

SELECT json_object(
    'kaggle_raw_rows', (SELECT count(*) FROM raw_accidents),
    'kaggle_invalid_required', (SELECT count(*) FROM raw_accidents) - (SELECT count(*) FROM elt_kaggle_valid),
    'kaggle_duplicate_ids', (SELECT count(*) FROM elt_kaggle_valid) - (SELECT count(*) FROM elt_kaggle_unique),
    'kaggle_kept_rows', (SELECT count(*) FROM elt_kaggle_unique),
    'nhtsa_raw_rows', (SELECT json_array_length(payload, '$.Results') FROM raw_nhtsa),
    'nhtsa_invalid_required', (SELECT json_array_length(payload, '$.Results') FROM raw_nhtsa) - (SELECT count(*) FROM elt_nhtsa_valid),
    'nhtsa_duplicate_keys', (SELECT count(*) FROM elt_nhtsa_valid) - (SELECT count(*) FROM elt_nhtsa_unique),
    'nhtsa_valid_rows', (SELECT count(*) FROM elt_nhtsa_unique),
    'end_time_repaired_rows', count(*) FILTER (WHERE end_time IS NULL),
    'distance_imputed_rows', count(*) FILTER (WHERE distance_mi IS NULL),
    'temperature_imputed_rows', count(*) FILTER (WHERE temperature_f IS NULL),
    'weather_unknown_rows', count(*) FILTER (WHERE weather_key = 0),
    'distance_iqr_clipped_rows', count(*) FILTER (WHERE distance_mi NOT BETWEEN distance_lower AND distance_upper),
    'temperature_iqr_clipped_rows', count(*) FILTER (WHERE temperature_f NOT BETWEEN temperature_lower AND temperature_upper),
    'nhtsa_matched_rows', (SELECT count(*) FROM fact_accident WHERE nhtsa_fatal_cases IS NOT NULL),
    'distance_iqr', json_object(
        'q1', coalesce(max(distance_q1), 0.0), 'median', coalesce(max(distance_median), 0.0),
        'q3', coalesce(max(distance_q3), 0.0), 'lower_fence', coalesce(max(distance_lower), 0.0),
        'upper_fence', coalesce(max(distance_upper), 0.0),
        'imputed_rows', count(*) FILTER (WHERE distance_mi IS NULL),
        'clipped_rows', count(*) FILTER (WHERE distance_mi NOT BETWEEN distance_lower AND distance_upper)
    ),
    'temperature_iqr', json_object(
        'q1', coalesce(max(temperature_q1), 0.0), 'median', coalesce(max(temperature_median), 0.0),
        'q3', coalesce(max(temperature_q3), 0.0), 'lower_fence', coalesce(max(temperature_lower), 0.0),
        'upper_fence', coalesce(max(temperature_upper), 0.0),
        'imputed_rows', count(*) FILTER (WHERE temperature_f IS NULL),
        'clipped_rows', count(*) FILTER (WHERE temperature_f NOT BETWEEN temperature_lower AND temperature_upper)
    )
)
FROM elt_kaggle_unique CROSS JOIN elt_limits;

DROP TABLE elt_accidents_clean;
DROP TABLE elt_limits;
DROP TABLE elt_nhtsa_unique;
DROP TABLE elt_nhtsa_valid;
DROP TABLE elt_kaggle_unique;
DROP TABLE elt_kaggle_valid;
