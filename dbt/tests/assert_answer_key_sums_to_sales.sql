-- The generator's known components, summed, are the simulated sales.
select
    week,
    geo_id,
    gap
from {{ ref('audit_sales_gap') }}
where abs(gap) > 0.001
