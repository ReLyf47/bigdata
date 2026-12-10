select 'minimum_rows' as failed_rule where (select count(*) from tubes_elt.fact_accident) < 200000
union all
select 'minimum_columns' where (
    select count(*) from information_schema.columns
    where table_schema = 'tubes_elt' and table_name = 'fact_accident'
) < 12
union all
select 'unique_id' where exists (select accident_id from tubes_elt.fact_accident group by accident_id having count(*) > 1)
union all
select 'null_check_required' where exists (
    select 1 from tubes_elt.fact_accident
    where accident_id is null or date_key is null or state_code is null or weather_key is null
       or start_time is null or end_time is null or severity is null or distance_mi is null
       or temperature_f is null or duration_min is null or distance_norm is null
       or temperature_norm is null or crash_hour is null or is_weekend is null or rush_hour is null
       or (nhtsa_fatal_cases is null) <> (nhtsa_fatalities is null)
       or (nhtsa_fatal_cases is null) <> (nhtsa_fatalities_per_case is null)
)
union all
select 'range_check' where exists (
    select 1 from tubes_elt.fact_accident
    where severity not between 1 and 4 or distance_mi < 0 or temperature_f not between -100 and 150
       or duration_min < 0 or distance_norm not between 0 and 1 or temperature_norm not between 0 and 1
       or crash_hour not between 0 and 23 or is_weekend not in (0, 1) or rush_hour not in (0, 1)
)
union all
select 'referential_integrity' where (select count(*) from tubes_elt.fact_accident) <> (select count(*) from tubes_elt.dashboard_accidents)
union all
select 'distribution' where (
    select count(distinct severity) <> 4
        or count(distinct state_code) < 30
        or count(distinct date_trunc('month', start_time)) < 36
        or count(*) filter (where nhtsa_fatal_cases is not null) <= 0
        or count(*) filter (where nhtsa_fatal_cases is not null) >= count(*)
    from tubes_elt.fact_accident
)
union all
select 'duration' where exists (select 1 from tubes_elt.fact_accident where abs(duration_min - extract(epoch from (end_time - start_time)) / 60) > 0.000001)
