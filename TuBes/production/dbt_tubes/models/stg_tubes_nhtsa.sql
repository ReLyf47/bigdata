with unpacked as (
    select raw._airbyte_raw_id, raw._airbyte_extracted_at, item.item_no,
           item.value->>'State' as raw_state, item.value->>'St_Case' as raw_case,
           item.value->>'Fatals' as raw_fatalities,
           substring(item.value->>'CrashDate' from '^/Date[(](-?[0-9]{1,15})(?:[+-][0-9]{4})?[)]/$')::bigint as epoch_ms
    from {{ source('airbyte', 'nhtsa') }} as raw
    cross join lateral jsonb_array_elements(case when jsonb_typeof(raw._airbyte_data->'Results') = 'array'
                                                then raw._airbyte_data->'Results' else '[]'::jsonb end)
        with ordinality as item(value, item_no)
), typed as (
    select *,
           case when raw_state ~ '^[0-9]{1,4}$' then raw_state::integer end as state_id,
           case when raw_case ~ '^[0-9]{1,15}$' then raw_case::bigint end as case_id,
           case when raw_fatalities ~ '^[0-9]{1,9}$' then raw_fatalities::integer end as fatalities,
           case when epoch_ms >= extract(epoch from timestamptz '2016-01-01 00:00:00+00') * 1000
                  and epoch_ms < extract(epoch from timestamptz '2101-01-01 00:00:00+00') * 1000
               then extract(year from to_timestamp(epoch_ms / 1000.0) at time zone 'UTC')::integer end as crash_year
    from unpacked
)
select _airbyte_raw_id, _airbyte_extracted_at, item_no, states.state_code, crash_year, case_id, fatalities,
       states.state_code is not null and crash_year is not null and coalesce(case_id > 0, false)
           and coalesce(fatalities > 0, false) as valid_required
from typed
left join {{ source('warehouse', 'ref_state') }} as states using (state_id)
