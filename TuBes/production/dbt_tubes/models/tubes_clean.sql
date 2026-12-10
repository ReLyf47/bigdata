with ranked as (
    select *, row_number() over (partition by accident_id order by _airbyte_extracted_at,_airbyte_raw_id) as occurrence
    from {{ ref('stg_tubes_accidents') }} where valid_required
), unique_rows as (
    select * from ranked where occurrence=1
), limits as (
    select percentile_cont(0.25) within group (order by distance_mi) as d1,
           percentile_cont(0.5) within group (order by distance_mi) as dm,
           percentile_cont(0.75) within group (order by distance_mi) as d3,
           percentile_cont(0.25) within group (order by temperature_f) as t1,
           percentile_cont(0.5) within group (order by temperature_f) as tm,
           percentile_cont(0.75) within group (order by temperature_f) as t3
    from unique_rows
), cleaned as (
    select accident_id,state_code,severity,start_time,coalesce(end_time,start_time) as end_time,weather_key,
           greatest(coalesce(d1-1.5*(d3-d1),0),least(coalesce(distance_mi,dm,0),coalesce(d3+1.5*(d3-d1),0))) as distance_mi,
           greatest(coalesce(t1-1.5*(t3-t1),0),least(coalesce(temperature_f,tm,0),coalesce(t3+1.5*(t3-t1),0))) as temperature_f
    from unique_rows cross join limits
), api_ranked as (
    select *,row_number() over (partition by state_code,crash_year,case_id
        order by _airbyte_extracted_at,_airbyte_raw_id,item_no) as occurrence
    from {{ ref('stg_tubes_nhtsa') }} where valid_required
), api as (
    select state_code,crash_year,count(*)::integer as nhtsa_fatal_cases,
           sum(fatalities)::integer as nhtsa_fatalities
    from api_ranked where occurrence=1 group by state_code,crash_year
), scale as (
    select min(distance_mi) as dmin,max(distance_mi)-min(distance_mi) as dspan,
           min(temperature_f) as tmin,max(temperature_f)-min(temperature_f) as tspan from cleaned
)
select accident_id,start_time::date as date_key,c.state_code,weather_key,start_time,end_time,severity,
       distance_mi,temperature_f,extract(epoch from (end_time-start_time))::double precision/60 as duration_min,
       coalesce((distance_mi-dmin)/nullif(dspan,0),0) as distance_norm,
       coalesce((temperature_f-tmin)/nullif(tspan,0),0) as temperature_norm,
       extract(hour from start_time)::integer as crash_hour,
       (extract(isodow from start_time)>=6)::integer as is_weekend,
       (extract(isodow from start_time)<6 and (extract(hour from start_time) between 7 and 9
           or extract(hour from start_time) between 16 and 18))::integer as rush_hour,
       nhtsa_fatal_cases,nhtsa_fatalities,nhtsa_fatalities::double precision/nullif(nhtsa_fatal_cases,0) as nhtsa_fatalities_per_case
from cleaned c cross join scale
left join api on api.state_code=c.state_code and api.crash_year=extract(year from start_time)
