{#
  a / b for whole numbers, rounded half up. DuckDB divides decimals as floating point, which puts
  some exact half cents on the wrong side (503829 / 120 = 4198.575 became 4198.57).
#}
{% macro round_div(a, b) -%}
    ((2 * ({{ a }}) + ({{ b }})) // nullif(2 * ({{ b }}), 0))
{%- endmacro %}
