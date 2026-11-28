select
    week,
    cast(week as varchar) as week_key,
    sum(sales) as sales
from {{ ref('stg_sales') }}
group by week
