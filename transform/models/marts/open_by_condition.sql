-- A study can list several conditions and counts once in each.
select
    conditions.condition_name,
    count(distinct conditions.nct_id) as open_studies
from {{ ref('stg_study_conditions') }} as conditions
inner join {{ ref('open_studies') }} as studies using (nct_id)
group by conditions.condition_name
