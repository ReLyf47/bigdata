with raw_values as (
    select _airbyte_raw_id, _airbyte_extracted_at,
           nullif(btrim(_airbyte_data->>'ID'), '') as accident_id,
           upper(btrim(_airbyte_data->>'State')) as state_code,
           btrim(_airbyte_data->>'Severity') as raw_severity,
           btrim(_airbyte_data->>'Start_Time') as raw_start,
           btrim(_airbyte_data->>'End_Time') as raw_end,
           btrim(_airbyte_data->>'Distance(mi)') as raw_distance,
           btrim(_airbyte_data->>'Temperature(F)') as raw_temperature,
           lower(btrim(_airbyte_data->>'Weather_Condition')) as weather
    from {{ source('airbyte', 'accidents') }}
), typed as (
    select *,
           case when raw_severity in ('1', '2', '3', '4') then raw_severity::integer end as severity,
           {{ kaggle_timestamp('raw_start') }} as start_time,
           {{ kaggle_timestamp('raw_end') }} as end_time,
           {{ kaggle_decimal('raw_distance') }} as distance_mi,
           {{ kaggle_decimal('raw_temperature') }} as temperature_f
    from raw_values
)
select _airbyte_raw_id, _airbyte_extracted_at, accident_id, typed.state_code, severity, start_time,
       case when end_time >= start_time then end_time end as end_time,
       case when distance_mi >= 0 then distance_mi end as distance_mi,
       case when temperature_f between -100 and 150 then temperature_f end as temperature_f,
       case
           when weather is null or weather in ('', 'unknown') then 0
           when weather ~ 'snow|sleet|ice|wintry' then 4
           when weather ~ 'rain|drizzle|thunder' then 3
           when weather ~ 'fog|mist|haze|smoke' then 5
           when weather ~ 'cloud|overcast' then 2
           when weather ~ 'fair|clear' then 1
           else 6
       end as weather_key,
       accident_id is not null and start_time is not null and severity is not null and states.state_code is not null
           as valid_required
from typed
left join {{ source('warehouse', 'ref_state') }} as states using (state_code)
