-- Staging model: extract raw attributes from Airbyte JSONB payload (no filtering yet)
SELECT
    _airbyte_raw_id,
    _airbyte_extracted_at,
    TRIM(_airbyte_data->>'ID') AS "ID",
    NULLIF(TRIM(_airbyte_data->>'Severity'), '')::INTEGER AS "Severity",
    TRIM(_airbyte_data->>'Severity_Label') AS "Severity_Label",
    NULLIF(TRIM(_airbyte_data->>'Start_Time'), '')::TIMESTAMP AS "Start_Time",
    NULLIF(TRIM(_airbyte_data->>'End_Time'), '')::TIMESTAMP AS "End_Time",
    NULLIF(TRIM(_airbyte_data->>'Duration_Minutes'), '')::DOUBLE PRECISION AS "Duration_Minutes",
    NULLIF(TRIM(_airbyte_data->>'Hour'), '')::INTEGER AS "Hour",
    TRIM(_airbyte_data->>'Day_of_Week') AS "Day_of_Week",
    INITCAP(TRIM(_airbyte_data->>'City')) AS "City",
    INITCAP(TRIM(_airbyte_data->>'County')) AS "County",
    UPPER(TRIM(_airbyte_data->>'State')) AS "State",
    TRIM(_airbyte_data->>'NHTSA_Fatality_Risk_Tier') AS "NHTSA_Fatality_Risk_Tier",
    NULLIF(TRIM(_airbyte_data->>'NHTSA_API_Latest_FARS_Year'), '')::INTEGER AS "NHTSA_API_Latest_FARS_Year",
    NULLIF(TRIM(_airbyte_data->>'Temperature(F)'), '')::DOUBLE PRECISION AS "Temperature(F)",
    NULLIF(TRIM(_airbyte_data->>'Humidity(%)'), '')::DOUBLE PRECISION AS "Humidity(%)",
    NULLIF(TRIM(_airbyte_data->>'Visibility(mi)'), '')::DOUBLE PRECISION AS "Visibility(mi)",
    TRIM(_airbyte_data->>'Weather_Condition') AS "Weather_Condition",
    TRIM(_airbyte_data->>'Data_Source') AS "Data_Source"
FROM {{ source('raw', 'raw_raw__stream_accidents_raw') }}
