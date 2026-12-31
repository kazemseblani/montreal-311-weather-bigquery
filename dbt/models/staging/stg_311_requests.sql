-- One row per 311 contact. Text columns are trimmed and typed here.
-- Timestamps are DATETIME (no time zone) because the source file states none.

with source as (

    select * from {{ source('raw_311', 'requetes311') }}

),

renamed as (

    select
        nullif(trim(ID_UNIQUE), '')                         as request_id,
        nullif(trim(NATURE), '')                            as request_nature_fr,
        case trim(NATURE)
            when 'Requete'     then 'Request'
            when 'Information' then 'Information'
            when 'Commentaire' then 'Comment'
            when 'Plainte'     then 'Complaint'
        end                                                 as request_nature,
        nullif(trim(ACTI_NOM), '')                          as activity_name,
        nullif(trim(ARRONDISSEMENT), '')                    as borough_name,
        nullif(trim(UNITE_RESP_PARENT), '')                 as responsible_unit,
        nullif(trim(PROVENANCE_ORIGINALE), '')              as channel_name,
        safe_cast(nullif(trim(DDS_DATE_CREATION), '') as datetime)    as created_at,
        nullif(trim(DERNIER_STATUT), '')                    as last_status,
        safe_cast(nullif(trim(DATE_DERNIER_STATUT), '') as datetime)  as last_status_at
    from source

)

select * from renamed
