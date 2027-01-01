select
    phase,
    count(*) as open_studies
from {{ ref('open_studies') }}
group by phase
