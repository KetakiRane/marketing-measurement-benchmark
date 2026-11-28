select
    week,
    geo_id,
    sales
from {{ ref('stg_sales') }}
