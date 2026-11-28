select
    geo_id,
    assignment,
    channel,
    test_start,
    test_end,
    weight
from {{ ref('stg_experiment') }}
