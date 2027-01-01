-- Every open study has exactly one phase, and the yearly counts cover every stored study.
select 'phases' as total
where (select sum(open_studies) from {{ ref('open_by_phase') }})
    <> (select count(*) from {{ ref('open_studies') }})
union all
select 'years' as total
where (select sum(studies) from {{ ref('registered_by_year') }})
    <> (select count(*) from {{ source('raw', 'studies') }})
