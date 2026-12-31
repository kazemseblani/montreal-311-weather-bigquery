-- One row per calendar day and per top-N 311 activity (N = var top_activity_count),
-- zero-filled, with that day's weather. Less busy activities are left out.

with requests as (

    select
        date(created_at) as request_date,
        activity_name
    from {{ ref('stg_311_requests') }}
    where created_at is not null
      and activity_name is not null

),

top_activities as (

    select
        activity_name,
        count(*) as activity_total
    from requests
    group by activity_name
    order by activity_total desc, activity_name
    limit {{ var('top_activity_count') }}

),

daily as (

    select
        r.request_date,
        r.activity_name,
        count(*) as contacts
    from requests r
    inner join top_activities t
        on t.activity_name = r.activity_name
    group by r.request_date, r.activity_name

),

days as (

    select * from {{ ref('fct_daily_requests_weather') }}

)

select
    d.calendar_date,
    d.year,
    d.month,
    d.is_weekend,
    d.temp_mean_c,
    d.rain_mm,
    d.snowfall_cm,
    d.is_snow_day,
    d.is_rain_day,
    d.is_freezing_day,
    d.is_hot_day,
    t.activity_name,
    coalesce(x.contacts, 0) as contacts
from days d
cross join top_activities t
left join daily x
    on  x.request_date  = d.calendar_date
    and x.activity_name = t.activity_name
