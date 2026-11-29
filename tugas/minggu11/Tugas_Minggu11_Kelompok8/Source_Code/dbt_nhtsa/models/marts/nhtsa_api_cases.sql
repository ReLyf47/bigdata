{{
    config(
        materialized='table',
        post_hook=[
            'CREATE INDEX IF NOT EXISTS idx_analytics_api_cases_date ON {{ this }} ("Crash_Date")',
            'CREATE INDEX IF NOT EXISTS idx_analytics_api_cases_state ON {{ this }} ("State")',
            'GRANT USAGE ON SCHEMA analytics TO postgres, authenticated',
            'GRANT SELECT ON {{ this }} TO postgres, authenticated'
        ]
    )
}}

WITH states_dim AS (
    SELECT
        "NHTSA_State_ID" AS state_id,
        UPPER(TRIM("State")) AS state_code,
        TRIM("NHTSA_Region") AS nhtsa_region
    FROM {{ ref('nhtsa_states') }}
),
risk_dim AS (
    SELECT DISTINCT "State", "NHTSA_Fatality_Risk_Tier"
    FROM {{ ref('accidents') }}
),
valid_dates AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY state_id, "St_Case", "Crash_Date" ORDER BY _airbyte_raw_id, _item_idx) AS _rn
    FROM {{ ref('stg_nhtsa_api_cases') }}
    WHERE "Crash_Date" IS NOT NULL
      AND EXTRACT(YEAR FROM "Crash_Date") BETWEEN 2020 AND 2026
)
SELECT
    v."St_Case",
    s.state_code AS "State",
    v."StateName",
    v."CountyName",
    v."Crash_Date",
    v."Fatals",
    v."Peds",
    v."Persons",
    v."TotalVehicles",
    s.nhtsa_region AS "NHTSA_Region",
    COALESCE(r."NHTSA_Fatality_Risk_Tier", 'Low') AS "Fatality_Risk_Tier",
    'NHTSA_CrashAPI_Live' AS "Data_Source"
FROM valid_dates v
INNER JOIN states_dim s ON v.state_id = s.state_id
LEFT JOIN risk_dim r ON s.state_code = r."State"
WHERE v._rn = 1
  AND v."Fatals" >= 1
  AND v."Persons" >= 1
  AND v."TotalVehicles" >= 1
  AND v."Peds" >= 0
