-- One row for each study. Registry dates can be a full day or only a month ("2026-03").
with source as (
    select
        nct_id,
        last_update_posted,
        document -> '$.protocolSection' as study
    from {{ source('raw', 'studies') }}
)

select
    nct_id,
    study ->> '$.identificationModule.briefTitle' as title,
    study ->> '$.statusModule.overallStatus' as overall_status,
    study ->> '$.designModule.studyType' as study_type,
    study ->> '$.sponsorCollaboratorsModule.leadSponsor.class' as sponsor_class,
    study ->> '$.statusModule.startDateStruct.date' as start_date_published,
    (study ->> '$.statusModule.studyFirstPostDateStruct.date')::date as first_posted,
    last_update_posted,
    (study ->> '$.designModule.enrollmentInfo.count')::bigint as participants,
    study ->> '$.designModule.enrollmentInfo.type' as participants_type
from source
