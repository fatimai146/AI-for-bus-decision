select * from (
    select *, lag(share_still_working) over (partition by start_type, role, worker_type order by day) as previous_share
    from {{ ref('new_hire_survival') }}
) s
where share_still_working > previous_share + 0.000001 or share_still_working not between 0 and 1
