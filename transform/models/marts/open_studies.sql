-- Studies that look for participants now: the study is recruiting, and at least one of its
-- sites in the six countries is recruiting too. A study can recruit in the United States
-- while its site in Colombia has not opened yet, so the study's own status is not enough.
with open_sites as (
    select
        nct_id,
        list(distinct country order by country) as countries,
        count(*) as open_sites
    from {{ ref('stg_study_sites') }}
    where site_status = 'RECRUITING'
    group by nct_id
)

select
    studies.nct_id,
    studies.title,
    studies.first_posted,
    phases.phase,
    open_sites.countries,
    open_sites.open_sites
from {{ ref('stg_studies') }} as studies
inner join open_sites using (nct_id)
inner join {{ ref('stg_study_phases') }} as phases using (nct_id)
where studies.overall_status = 'RECRUITING'
