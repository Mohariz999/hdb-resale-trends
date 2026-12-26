{#
  "KALLANG/WHAMPOA" -> "Kallang/Whampoa", "ST. GEORGE'S LANE" -> "St. George's Lane".
  DuckDB has no initcap. An apostrophe counts as part of the word, so the S stays lower case.
#}
{% macro title_case(column) -%}
    array_to_string(
        list_transform(
            regexp_extract_all(lower(trim({{ column }})), '[a-z0-9'']+|[^a-z0-9'']+'),
            lambda w: upper(w[1]) || w[2:]
        ),
        ''
    )
{%- endmacro %}
