{#
  A stable id for a dimension row: the md5 of its natural key. The fact and the dimension
  compute the same key independently, and rebuilds never change it.
#}
{% macro surrogate_key(column) -%}
    md5(coalesce(cast({{ column }} as varchar), ''))
{%- endmacro %}
