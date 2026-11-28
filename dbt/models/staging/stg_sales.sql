select
    cast(week as date) as week,
    geo_id,
    cast(sales as double) as sales
from read_csv_auto('{{ var("data_root") }}/observed/sales.csv', header = true)
