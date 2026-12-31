-- The activity mart keeps only the top activities, so it can never hold more contacts than the daily mart.
with activity as (
    select sum(contacts) as contacts from {{ ref('fct_daily_activity_weather') }}
),
daily as (
    select sum(total_contacts) as contacts from {{ ref('fct_daily_requests_weather') }}
)
select activity.contacts as activity_contacts, daily.contacts as daily_contacts
from activity
cross join daily
where activity.contacts > daily.contacts
