-- The daily mart must account for every 311 contact in its date range.
with mart as (

    select
        sum(total_contacts) as contacts,
        min(calendar_date)  as first_day,
        max(calendar_date)  as last_day
    from {{ ref('fct_daily_requests_weather') }}

),

staging as (

    select count(*) as contacts
    from {{ ref('stg_311_requests') }}
    where created_at is not null
      and date(created_at) between (select first_day from mart) and (select last_day from mart)

)

select
    mart.contacts    as mart_contacts,
    staging.contacts as staging_contacts
from mart
cross join staging
where mart.contacts != staging.contacts
