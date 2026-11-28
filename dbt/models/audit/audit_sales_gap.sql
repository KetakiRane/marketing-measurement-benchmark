with components as (
    select
        week,
        geo_id,
        sum(amount) as component_sum
    from {{ ref('stg_components') }}
    group by week, geo_id
),
sales as (
    select
        week,
        geo_id,
        sales
    from {{ ref('stg_sales') }}
)
select
    components.week,
    components.geo_id,
    components.component_sum,
    sales.sales,
    components.component_sum - sales.sales as gap
from components
inner join sales
    on components.week = sales.week
    and components.geo_id = sales.geo_id
