select
    week,
    geo_id,
    channel,
    spend
from {{ ref('stg_spend') }}
