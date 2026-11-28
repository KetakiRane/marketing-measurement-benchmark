select
    cast(week as date) as week,
    geo_id,
    channel,
    cast(spend as double) as spend,
    cast(impressions as double) as impressions,
    cast(clicks as double) as clicks
from read_csv_auto('{{ var("data_root") }}/observed/spend.csv', header = true)
