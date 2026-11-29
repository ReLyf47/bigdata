{{
    config(
        materialized='table',
        pre_hook="SET statement_timeout = '300000';",
        post_hook=[
            'CREATE INDEX IF NOT EXISTS idx_analytics_accidents_date ON {{ this }} ("Accident_Date")',
            'CREATE INDEX IF NOT EXISTS idx_analytics_accidents_state ON {{ this }} ("State")',
            'CREATE INDEX IF NOT EXISTS idx_analytics_accidents_weather ON {{ this }} ("Weather_Group")',
            'GRANT USAGE ON SCHEMA analytics TO postgres, authenticated',
            'GRANT SELECT ON {{ this }} TO postgres, authenticated'
        ]
    )
}}

WITH states_dim AS (
    SELECT
        UPPER(TRIM("State")) AS state_code,
        "NHTSA_State_ID" AS nhtsa_state_id_ref,
        TRIM("NHTSA_State_Name") AS nhtsa_state_name_ref,
        TRIM("NHTSA_Region") AS nhtsa_region_ref
    FROM {{ ref('nhtsa_states') }}
),
dedup AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY "ID" ORDER BY _airbyte_raw_id) AS _rn
    FROM {{ ref('stg_accidents') }}
    WHERE "Start_Time" IS NOT NULL
      AND "End_Time" IS NOT NULL
),
validated AS (
    SELECT
        d."ID",
        d."Severity",
        d."Severity_Label",
        d."Start_Time",
        d."End_Time",
        d."Start_Time"::DATE AS "Accident_Date",
        EXTRACT(MONTH FROM d."Start_Time")::INTEGER AS "Month",
        d."Hour",
        d."Day_of_Week",
        CASE WHEN EXTRACT(ISODOW FROM d."Start_Time") IN (6, 7) THEN 1 ELSE 0 END AS "Is_Weekend",
        d."Duration_Minutes",
        CASE
            WHEN d."Duration_Minutes" < 30 THEN 'Short (<30m)'
            WHEN d."Duration_Minutes" <= 120 THEN 'Medium (30-120m)'
            ELSE 'Long (>120m)'
        END AS "Duration_Category",
        d."City",
        d."County",
        d."State",
        s.nhtsa_state_id_ref AS "NHTSA_State_ID",
        s.nhtsa_state_name_ref AS "NHTSA_State_Name",
        s.nhtsa_region_ref AS "NHTSA_Region",
        d."NHTSA_Fatality_Risk_Tier",
        d."NHTSA_API_Latest_FARS_Year",
        d."Temperature(F)",
        d."Humidity(%)",
        d."Visibility(mi)",
        d."Weather_Condition",
        CASE
            WHEN LOWER(d."Weather_Condition") LIKE 'n/a%' OR LOWER(d."Weather_Condition") IN ('nan', 'none', 'unknown') THEN 'Other'
            WHEN LOWER(d."Weather_Condition") ~ '(thunder|t-storm|storm|squall|hail)' THEN 'Storm'
            WHEN LOWER(d."Weather_Condition") ~ '(snow|sleet|freezing|wintry|ice)' THEN 'Snow/Ice'
            WHEN LOWER(d."Weather_Condition") ~ '(rain|drizzle|shower|precipitation)' THEN 'Rain'
            WHEN LOWER(d."Weather_Condition") ~ '(fog|mist|haze|smoke|dust)' THEN 'Fog/Haze'
            WHEN LOWER(d."Weather_Condition") ~ '(cloudy|overcast)' THEN 'Cloudy'
            WHEN LOWER(d."Weather_Condition") ~ '(fair|clear)' THEN 'Clear'
            ELSE 'Other'
        END AS "Weather_Group",
        d."Data_Source"
    FROM dedup d
    INNER JOIN states_dim s ON d."State" = s.state_code
    WHERE d._rn = 1
      AND d."Severity" BETWEEN 1 AND 4
      AND d."Duration_Minutes" BETWEEN 0 AND 1440
      AND d."Temperature(F)" BETWEEN -40 AND 125
      AND d."Humidity(%)" BETWEEN 0 AND 100
      AND d."Visibility(mi)" BETWEEN 0 AND 50
)
SELECT
    "ID",
    "Severity",
    "Severity_Label",
    "Start_Time",
    "End_Time",
    "Accident_Date",
    "Month",
    "Hour",
    "Day_of_Week",
    "Is_Weekend",
    "Duration_Minutes",
    "Duration_Category",
    "City",
    "County",
    "State",
    "NHTSA_State_ID",
    "NHTSA_State_Name",
    "NHTSA_Region",
    "NHTSA_Fatality_Risk_Tier",
    "NHTSA_API_Latest_FARS_Year",
    "Temperature(F)",
    "Humidity(%)",
    "Visibility(mi)",
    "Weather_Condition",
    "Weather_Group",
    CASE "Weather_Group"
        WHEN 'Clear' THEN 0
        WHEN 'Cloudy' THEN 1
        WHEN 'Fog/Haze' THEN 2
        WHEN 'Other' THEN 3
        WHEN 'Rain' THEN 4
        WHEN 'Snow/Ice' THEN 5
        WHEN 'Storm' THEN 6
    END AS "Weather_Code",
    "Data_Source"
FROM validated
ORDER BY "Start_Time" DESC, "ID" ASC
