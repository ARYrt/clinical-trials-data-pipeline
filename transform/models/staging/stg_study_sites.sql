-- One row for each place where a study happens. A city can have several sites in one study.
with sites as (
    select
        nct_id,
        unnest(from_json(
            document -> '$.protocolSection.contactsLocationsModule.locations',
            '[{"city": "VARCHAR", "country": "VARCHAR", "status": "VARCHAR"}]'
        )) as site
    from {{ source('raw', 'studies') }}
)

select
    nct_id,
    site.country as country,
    site.city as city,
    site.status as site_status
from sites
