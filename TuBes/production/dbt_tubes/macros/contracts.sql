{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ target.schema if custom_schema_name is none else custom_schema_name | trim }}
{%- endmacro %}

{% macro kaggle_timestamp(value) -%}
    case when {{ value }} ~ '^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])[ T]([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]([.][0-9]+)?$'
        then case when left({{ value }}, 4)::integer > 0 then
            case when substring({{ value }}, 9, 2)::integer <= extract(day from (
                make_date(left({{ value }}, 4)::integer, substring({{ value }}, 6, 2)::integer, 1)
                + interval '1 month -1 day'
            )) then replace(left({{ value }}, 19), 'T', ' ')::timestamp without time zone end
        end
    end
{%- endmacro %}

{% macro kaggle_decimal(value) -%}
    case when {{ value }} ~ '^[+-]?([0-9]{1,24}([.][0-9]{0,24})?|[.][0-9]{1,24})([eE][+-]?[0-9]{1,2})?$'
        then {{ value }}::double precision end
{%- endmacro %}
