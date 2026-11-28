select
    geo_id,
    assignment,
    channel,
    cast(test_start as date) as test_start,
    cast(test_end as date) as test_end,
    cast(weight as double) as weight
from read_csv_auto('{{ var("data_root") }}/observed/experiment.csv', header = true)
