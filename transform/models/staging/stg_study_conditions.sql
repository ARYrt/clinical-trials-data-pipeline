-- One row for each condition of a study. The registry accepts free text, so the same
-- condition has several names. The seed condition_names joins the most common ones.
-- For the rest, capital letters are ignored and the most used spelling is kept.
with published as (
    select
        nct_id,
        trim(unnest(from_json(
            document -> '$.protocolSection.conditionsModule.conditions', '["VARCHAR"]'
        ))) as published_name
    from {{ source('raw', 'studies') }}
),

joined as (
    select
        published.nct_id,
        published.published_name,
        names.common_name,
        lower(coalesce(names.common_name, published.published_name)) as condition_key
    from published
    left join {{ ref('condition_names') }} as names
        on lower(published.published_name) = names.published_name
    where published.published_name <> ''
),

labels as (
    select
        condition_key,
        coalesce(max(common_name), mode(published_name order by published_name)) as condition_name
    from joined
    group by condition_key
)

select distinct
    joined.nct_id,
    labels.condition_name
from joined
inner join labels using (condition_key)
