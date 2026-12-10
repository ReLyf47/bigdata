{% macro publish_elt() %}
{% call statement('publish', fetch_result=False, auto_begin=True) %}
    set local statement_timeout = 0;
    select pg_advisory_xact_lock(hashtext('tubes_elt'));
    create temp table _tubes_clean_tmp on commit drop as
        select * from {{ ref('tubes_clean') }};
    truncate tubes_elt.fact_accident,tubes_elt.dim_state,tubes_elt.dim_date,tubes_elt.dim_weather;
    insert into tubes_elt.dim_state select state_code,state_name from tubes_elt.ref_state;
    insert into tubes_elt.dim_date
        select distinct date_key,date_key,extract(year from date_key)::integer,
            extract(month from date_key)::integer,extract(isodow from date_key)::integer-1
        from _tubes_clean_tmp;
    insert into tubes_elt.dim_weather values
        (0,'Unknown'),(1,'Clear'),(2,'Cloudy'),(3,'Rain'),(4,'Snow'),(5,'Fog'),(6,'Other');
    insert into tubes_elt.fact_accident select * from _tubes_clean_tmp;
    do $$ begin
        if (select count(*) from tubes_elt.fact_accident)<200000 then
            raise exception 'TuBes ELT fewer than 200000 facts';
        end if;
    end $$;
{% endcall %}
{% do adapter.commit() %}
{% endmacro %}
