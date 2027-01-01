-- Use the schema names as written ("marts"), without the "main_" that dbt adds.
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name or target.schema }}
{%- endmacro %}
