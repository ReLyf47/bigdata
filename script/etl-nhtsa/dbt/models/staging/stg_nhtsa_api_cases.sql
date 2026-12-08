-- Staging model: unnest Airbyte JSONB Results array from NHTSA CrashAPI raw payload
WITH raw_payload AS (
    SELECT
        _airbyte_raw_id,
        _airbyte_extracted_at,
        elem.ordinality AS _item_idx,
        elem.item AS item
    FROM {{ source('raw', 'raw_raw__stream_nhtsa_api_cases_raw') }},
    LATERAL jsonb_array_elements(_airbyte_data->'Results') WITH ORDINALITY AS elem(item, ordinality)
)
SELECT
    _airbyte_raw_id,
    _airbyte_extracted_at,
    _item_idx,
    NULLIF(TRIM(item->>'St_Case'), '')::INTEGER AS "St_Case",
    NULLIF(TRIM(item->>'State'), '')::INTEGER AS state_id,
    INITCAP(TRIM(item->>'StateName')) AS "StateName",
    INITCAP(TRIM(REGEXP_REPLACE(item->>'CountyName', '\s*\(\d+\)\s*$', ''))) AS "CountyName",
    item->>'CrashDate' AS crash_date_raw,
    (TIMESTAMP 'epoch' + (SUBSTRING(item->>'CrashDate' FROM '/Date\((-?\d+)')::BIGINT / 1000.0) * INTERVAL '1 second') AS "Crash_Date",
    NULLIF(TRIM(item->>'Fatals'), '')::INTEGER AS "Fatals",
    NULLIF(TRIM(item->>'Peds'), '')::INTEGER AS "Peds",
    NULLIF(TRIM(item->>'Persons'), '')::INTEGER AS "Persons",
    NULLIF(TRIM(item->>'TotalVehicles'), '')::INTEGER AS "TotalVehicles"
FROM raw_payload
