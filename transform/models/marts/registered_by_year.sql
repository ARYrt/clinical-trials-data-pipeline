select
    year(first_posted) as registered_year,
    count(*) as studies
from {{ ref('stg_studies') }}
group by registered_year
