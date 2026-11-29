-- Singular dbt test: verify raw layer retention and zero invalid records in analytics layer
WITH checks AS (
    SELECT 'raw_accidents_empty' AS failure_reason
    WHERE (SELECT COUNT(*) FROM {{ source('raw', 'raw_raw__stream_accidents_raw') }}) < 266656

    UNION ALL

    SELECT 'raw_nhtsa_api_empty' AS failure_reason
    WHERE (SELECT COALESCE(SUM(jsonb_array_length(_airbyte_data->'Results')), 0)
           FROM {{ source('raw', 'raw_raw__stream_nhtsa_api_cases_raw') }}) < 8798

    UNION ALL

    SELECT 'analytics_accidents_mismatch' AS failure_reason
    WHERE (SELECT COUNT(*) FROM {{ ref('accidents') }}) <> 266656

    UNION ALL

    SELECT 'analytics_api_invalid_dates_present' AS failure_reason
    WHERE EXISTS (
        SELECT 1 FROM {{ ref('nhtsa_api_cases') }}
        WHERE EXTRACT(YEAR FROM "Crash_Date") < 2020
    )

    UNION ALL

    SELECT 'analytics_api_invalid_metrics_present' AS failure_reason
    WHERE EXISTS (
        SELECT 1 FROM {{ ref('nhtsa_api_cases') }}
        WHERE "Persons" < 1 OR "Fatals" < 1 OR "TotalVehicles" < 1
    )
)
SELECT * FROM checks
