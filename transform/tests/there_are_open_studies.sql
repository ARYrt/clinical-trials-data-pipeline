-- Fails when no study is open. That would mean the registry changed its format.
select count(*) as open_studies
from {{ ref('open_studies') }}
having count(*) = 0
