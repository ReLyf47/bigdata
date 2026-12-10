CREATE TABLE IF NOT EXISTS ref_state (
    state_code TEXT PRIMARY KEY,
    state_name TEXT NOT NULL,
    state_id INTEGER NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_state (
    state_code TEXT PRIMARY KEY REFERENCES ref_state(state_code),
    state_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key DATE PRIMARY KEY,
    crash_date DATE NOT NULL CHECK (crash_date = date_key),
    crash_year INTEGER NOT NULL,
    crash_month INTEGER NOT NULL CHECK (crash_month BETWEEN 1 AND 12),
    weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6)
);

CREATE TABLE IF NOT EXISTS dim_weather (
    weather_key INTEGER PRIMARY KEY CHECK (weather_key BETWEEN 0 AND 6),
    weather_group TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS fact_accident (
    accident_id TEXT PRIMARY KEY CHECK (length(accident_id) > 0),
    date_key DATE NOT NULL REFERENCES dim_date(date_key),
    state_code TEXT NOT NULL REFERENCES dim_state(state_code),
    weather_key INTEGER NOT NULL REFERENCES dim_weather(weather_key),
    start_time TIMESTAMP NOT NULL CHECK (start_time::date = date_key),
    end_time TIMESTAMP NOT NULL CHECK (end_time >= start_time),
    severity INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 4),
    distance_mi DOUBLE PRECISION NOT NULL CHECK (distance_mi >= 0),
    temperature_f DOUBLE PRECISION NOT NULL CHECK (temperature_f BETWEEN -100 AND 150),
    duration_min DOUBLE PRECISION NOT NULL CHECK (duration_min >= 0),
    distance_norm DOUBLE PRECISION NOT NULL CHECK (distance_norm BETWEEN 0 AND 1),
    temperature_norm DOUBLE PRECISION NOT NULL CHECK (temperature_norm BETWEEN 0 AND 1),
    crash_hour INTEGER NOT NULL CHECK (crash_hour BETWEEN 0 AND 23),
    is_weekend INTEGER NOT NULL CHECK (is_weekend IN (0, 1)),
    rush_hour INTEGER NOT NULL CHECK (rush_hour IN (0, 1)),
    nhtsa_fatal_cases INTEGER,
    nhtsa_fatalities INTEGER,
    nhtsa_fatalities_per_case DOUBLE PRECISION,
    CHECK (
        (nhtsa_fatal_cases IS NULL AND nhtsa_fatalities IS NULL AND nhtsa_fatalities_per_case IS NULL)
        OR (nhtsa_fatal_cases IS NOT NULL AND nhtsa_fatal_cases > 0
            AND nhtsa_fatalities IS NOT NULL AND nhtsa_fatalities >= nhtsa_fatal_cases
            AND nhtsa_fatalities_per_case IS NOT NULL AND nhtsa_fatalities_per_case >= 1)
    )
);

CREATE INDEX IF NOT EXISTS ix_fact_date ON fact_accident(date_key);
CREATE INDEX IF NOT EXISTS ix_fact_state_severity ON fact_accident(state_code, severity);
CREATE INDEX IF NOT EXISTS ix_fact_weather ON fact_accident(weather_key);

CREATE OR REPLACE VIEW dashboard_accidents AS
SELECT f.*, d.crash_date, d.crash_year, d.crash_month, d.weekday, s.state_name, w.weather_group
FROM fact_accident AS f
JOIN dim_date AS d USING (date_key)
JOIN dim_state AS s USING (state_code)
JOIN dim_weather AS w USING (weather_key);

CREATE OR REPLACE VIEW monthly_accident_metrics AS
SELECT to_char(date_key, 'YYYY-MM') AS crash_month, count(*) AS accidents,
       sum((severity = 4)::integer) AS severity_4, avg(duration_min) AS avg_duration_min
FROM fact_accident
GROUP BY to_char(date_key, 'YYYY-MM');

CREATE OR REPLACE VIEW nhtsa_state_year_context AS
SELECT state_code, crash_year, max(nhtsa_fatal_cases) AS nhtsa_fatal_cases,
       max(nhtsa_fatalities) AS nhtsa_fatalities,
       max(nhtsa_fatalities_per_case) AS nhtsa_fatalities_per_case,
       count(*) AS sampled_kaggle_accidents
FROM dashboard_accidents
WHERE nhtsa_fatal_cases IS NOT NULL
GROUP BY state_code, crash_year;
