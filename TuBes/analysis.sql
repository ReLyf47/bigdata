-- 01 KPI keseluruhan
SELECT count(*) AS accidents, sum(severity = 4) AS severity_4,
       round(100.0 * avg(severity = 4), 2) AS severity_4_pct,
       round(avg(duration_min), 2) AS avg_duration_min,
       round(100.0 * avg(nhtsa_fatal_cases IS NOT NULL), 2) AS nhtsa_join_coverage_pct
FROM fact_accident;

-- 02 Tren tahunan
SELECT crash_year, count(*) AS accidents, sum(severity = 4) AS severity_4
FROM dashboard_accidents GROUP BY crash_year ORDER BY crash_year;

-- 03 Tren bulanan
SELECT crash_month, accidents, severity_4, round(avg_duration_min, 2) AS avg_duration_min
FROM monthly_accident_metrics ORDER BY crash_month;

-- 04 Distribusi severity
SELECT severity, count(*) AS accidents,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS pct
FROM fact_accident GROUP BY severity ORDER BY severity;

-- 05 Perbandingan 10 state dengan volume tertinggi
SELECT state_code, state_name, count(*) AS accidents, sum(severity = 4) AS severity_4
FROM dashboard_accidents GROUP BY state_code, state_name
ORDER BY accidents DESC, state_code LIMIT 10;

-- 06 Cuaca dan durasi
SELECT weather_group, count(*) AS accidents, round(avg(duration_min), 2) AS avg_duration_min,
       round(100.0 * avg(severity = 4), 2) AS severity_4_pct
FROM dashboard_accidents GROUP BY weather_group ORDER BY accidents DESC, weather_group;

-- 07 Jam kejadian dan jam sibuk
SELECT crash_hour, count(*) AS accidents, sum(rush_hour) AS rush_hour_accidents
FROM fact_accident GROUP BY crash_hour ORDER BY crash_hour;

-- 08 Konteks fatal NHTSA per state-year
SELECT state_code, crash_year, nhtsa_fatal_cases, nhtsa_fatalities,
       round(nhtsa_fatalities_per_case, 4) AS nhtsa_fatalities_per_case,
       sampled_kaggle_accidents
FROM nhtsa_state_year_context ORDER BY state_code, crash_year;
