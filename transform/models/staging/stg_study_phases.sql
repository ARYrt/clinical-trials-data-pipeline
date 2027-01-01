-- One row for each study, with one phase label. A study can combine two phases.
with phases as (
    select
        nct_id,
        document ->> '$.protocolSection.designModule.studyType' as study_type,
        from_json(
            document -> '$.protocolSection.designModule.phases', '["VARCHAR"]'
        ) as phases
    from {{ source('raw', 'studies') }}
)

select
    nct_id,
    case
        when study_type = 'OBSERVATIONAL' then 'Observational'
        when phases = ['EARLY_PHASE1'] then 'Early phase 1'
        when phases = ['PHASE1'] then 'Phase 1'
        when phases = ['PHASE1', 'PHASE2'] then 'Phase 1 and 2'
        when phases = ['PHASE2'] then 'Phase 2'
        when phases = ['PHASE2', 'PHASE3'] then 'Phase 2 and 3'
        when phases = ['PHASE3'] then 'Phase 3'
        when phases = ['PHASE4'] then 'Phase 4'
        else 'No phase'
    end as phase
from phases
