-- Answer key. Marts do not ref this model. The audit does.
select
    cast(week as date) as week,
    geo_id,
    component,
    cast(amount as double) as amount
from read_csv_auto('{{ var("data_root") }}/answer_key/components.csv', header = true)
