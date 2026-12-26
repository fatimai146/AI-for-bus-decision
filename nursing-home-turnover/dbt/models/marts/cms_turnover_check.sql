-- Rebuilds CMS's annual turnover measure from raw shifts so it can be compared with the figure CMS
-- publishes. Six quarters: a baseline, the four measured, and one to confirm the last departures.
{% set periods = [
    ('care_compare_nov_2026', '2025-01-01'),
    ('vbp_fy2025', '2024-07-01'),
    ('vbp_fy2023_baseline', '2022-07-01'),
] %}
{% for name, start in periods %}
{% set d0 = "cast('" ~ start ~ "' as date)" %}
(
with all_spells as ({{ employment_spells(d0, 6) }}),
spells as (
    select * from all_spells
    where hours_first_90_days >= 120 and spell_start < {{ add_quarters(3, d0) }}
      -- CMS's guide does not say so, but its figures only reproduce if people who left before the
      -- measured year began are not counted as eligible
      and last_shift >= {{ add_quarters(1, d0) }}
),
flagged as (
    select *, last_shift >= {{ add_quarters(1, d0) }} and last_shift < {{ add_quarters(5, d0) }} as left_home
    from spells
),
reported as (
    select provnum from {{ ref('int_worker_quarters') }}
    where quarter_start >= {{ d0 }} and quarter_start < {{ add_quarters(6, d0) }}
    group by 1 having count(distinct quarter_start) = 6
),
-- every eligible worker leaving on the same day means the home changed its employee IDs
exits as (
    select provnum, last_shift, count(*) as exits from flagged
    where last_shift < {{ add_quarters(5, d0) }} group by 1, 2
),
id_change as (
    select e.provnum
    from exits e
    join flagged f on f.provnum = e.provnum and e.last_shift between f.spell_start and f.last_shift
    group by e.provnum, e.last_shift, e.exits
    having count(*) >= 5 and count(*) = e.exits
)
select '{{ name }}' as period, f.provnum,
    count(*) as eligible_staff,
    sum(case when left_home then 1 else 0 end) as departures,
    sum(case when left_home then 1 else 0 end) / cast(count(*) as {{ 'float' if target.type == 'snowflake' else 'double' }}) as turnover,
    {% if name == 'care_compare_nov_2026' %}max(p.cms_total_turnover)
    {% elif name == 'vbp_fy2025' %}max(v.vbp_turnover)
    {% else %}max(v.vbp_baseline_turnover){% endif %} as published_turnover
from flagged f
join reported r on f.provnum = r.provnum
left join {{ ref('stg_facilities') }} p on f.provnum = p.provnum
left join {{ ref('stg_vbp') }} v on f.provnum = v.provnum
where f.provnum not in (select provnum from id_change)
group by 2
having count(*) >= 5
)
{% if not loop.last %}union all{% endif %}
{% endfor %}
