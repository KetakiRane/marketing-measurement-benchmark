select
    week,
    channel,
    sum(spend) as spend,
    sum(impressions) as impressions,
    sum(clicks) as clicks,
    channel || '|' || cast(week as varchar) as channel_week_key
from {{ ref('stg_spend') }}
group by week, channel
