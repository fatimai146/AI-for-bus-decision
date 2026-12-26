{# Text to number; blanks and CMS placeholders such as '---' become null on both engines. #}
{% macro to_number(col) %}try_cast(nullif(trim({{ col }}), '') as {{ 'float' if target.type == 'snowflake' else 'double' }}){% endmacro %}

{% macro days_between(a, b) %}datediff('day', {{ a }}, {{ b }}){% endmacro %}

{% macro add_days(n, col) %}{% if target.type == 'snowflake' %}dateadd('day', {{ n }}, {{ col }}){% else %}cast({{ col }} + to_days(cast({{ n }} as integer)) as date){% endif %}{% endmacro %}

{% macro nursing_role(code) %}case when {{ code }} in (5, 6, 7) then 'RN' when {{ code }} in (8, 9) then 'LPN' when {{ code }} in (10, 11, 12) then 'Aide' end{% endmacro %}

{% macro quarter_index(col) %}(year({{ col }}) * 4 + quarter({{ col }})){% endmacro %}

{% macro add_quarters(n, col) %}{% if target.type == 'snowflake' %}dateadd('quarter', {{ n }}, {{ col }}){% else %}cast({{ col }} + to_months(cast(3 * ({{ n }}) as integer)) as date){% endif %}{% endmacro %}

{% macro quarter_end(col) %}{{ add_days(-1, add_quarters(1, col)) }}{% endmacro %}

{% macro add_months(n, col) %}{% if target.type == 'snowflake' %}dateadd('month', {{ n }}, {{ col }}){% else %}cast({{ col }} + to_months({{ n }}) as date){% endif %}{% endmacro %}
