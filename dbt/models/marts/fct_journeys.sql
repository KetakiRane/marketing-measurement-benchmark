select
    week,
    path,
    revenue
from {{ ref('stg_journeys') }}
