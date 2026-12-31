-- One row per busy 311 activity: how its weekday contacts change on snow, rain and hot days.
-- Each day is compared with the same activity's weekday average for its own year and month,
-- so seasonality is mostly removed. 100 means a typical day; 147 means 47% above typical.
-- Months where the activity averages fewer than var min_month_avg_contacts per weekday are skipped,
-- because ratios on near-zero counts are noise. Check the *_days columns before trusting an index.

with base as (

    select
        activity_name,
        is_snow_day,
        is_rain_day,
        is_hot_day,
        contacts,
        avg(contacts) over (partition by activity_name, year, month) as month_avg
    from {{ ref('fct_daily_activity_weather') }}
    where not is_weekend

),

usable as (

    select
        *,
        safe_divide(contacts, month_avg) as ratio
    from base
    where month_avg >= {{ var('min_month_avg_contacts') }}

)

select
    activity_name,
    sum(contacts)                                                  as contacts_in_scope,
    countif(is_snow_day)                                           as snow_days,
    round(100 * avg(if(is_snow_day, ratio, null)), 1)              as snow_day_index,
    countif(is_rain_day)                                           as rain_days,
    round(100 * avg(if(is_rain_day, ratio, null)), 1)              as rain_day_index,
    countif(is_hot_day)                                            as hot_days,
    round(100 * avg(if(is_hot_day, ratio, null)), 1)               as hot_day_index
from usable
group by activity_name
