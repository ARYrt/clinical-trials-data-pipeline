-- A study with open sites in two countries counts once in each, so the sum is above the total.
select
    sites.country,
    count(distinct sites.nct_id) as open_studies,
    count(*) as open_sites
from {{ ref('stg_study_sites') }} as sites
inner join {{ ref('open_studies') }} as studies using (nct_id)
where sites.site_status = 'RECRUITING'
group by sites.country
