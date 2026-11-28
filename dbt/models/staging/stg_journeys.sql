select
    cast(week as date) as week,
    path,
    cast(revenue as double) as revenue
from read_csv_auto('{{ var("data_root") }}/observed/journeys.csv', header = true)
