-- Does a weather flag change total 311 volume? Weekdays only, each day compared with the weekday
-- average of its own year and month, so seasonality is mostly removed. 100 = a typical day.

with base as (

    select
        total_contacts,
        is_snow_day,
        is_rain_day,
        is_freezing_day,
        is_hot_day,
        avg(total_contacts) over (partition by year, month) as month_avg
    from {{ ref('fct_daily_requests_weather') }}
    where not is_weekend

),

flags as (

    select 'Snow day' as flag, is_snow_day as flag_value, total_contacts, month_avg from base
    union all
    select 'Rain day', is_rain_day, total_contacts, month_avg from base
    union all
    select 'Freezing day', is_freezing_day, total_contacts, month_avg from base
    union all
    select 'Hot day', is_hot_day, total_contacts, month_avg from base

)

select
    flag,
    flag_value,
    count(*)                                                  as days,
    round(100 * avg(safe_divide(total_contacts, month_avg)), 1) as contacts_index
from flags
where flag_value is not null
group by flag, flag_value