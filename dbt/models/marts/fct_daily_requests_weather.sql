-- One row per calendar day, from the first to the last 311 date, with that day's weather.
-- Weather runs a few days past the last 311 date, so those days are left out
-- (otherwise they would show as days with zero contacts).

with requests as (

    select
        date(created_at) as request_date,
        request_nature
    from {{ ref('stg_311_requests') }}
    where created_at is not null

),

daily as (

    select
        request_date,
        count(*)                                  as total_contacts,
        countif(request_nature = 'Request')       as service_requests,
        countif(request_nature = 'Complaint')     as complaints,
        countif(request_nature = 'Comment')       as comments,
        countif(request_nature = 'Information')   as information_requests
    from requests
    group by request_date

),

weather as (

    select * from {{ ref('stg_weather_daily') }}

)

select
    w.weather_date                                              as calendar_date,
    extract(year from w.weather_date)                           as year,
    extract(month from w.weather_date)                          as month,
    format_date('%A', w.weather_date)                           as weekday_name,
    extract(dayofweek from w.weather_date) in (1, 7)            as is_weekend,

    w.temp_max_c,
    w.temp_min_c,
    (w.temp_max_c + w.temp_min_c) / 2                           as temp_mean_c,
    w.precipitation_mm,
    w.rain_mm,
    w.snowfall_cm,
    w.snowfall_cm >= {{ var('snow_day_min_cm') }}               as is_snow_day,
    w.rain_mm >= {{ var('rain_day_min_mm') }}                   as is_rain_day,
    w.temp_max_c < 0                                            as is_freezing_day,
    w.temp_max_c >= {{ var('hot_day_min_c') }}                  as is_hot_day,
    case
        when (w.temp_max_c + w.temp_min_c) / 2 < -10 then '1. below -10'
        when (w.temp_max_c + w.temp_min_c) / 2 < 0   then '2. -10 to 0'
        when (w.temp_max_c + w.temp_min_c) / 2 < 10  then '3. 0 to 10'
        when (w.temp_max_c + w.temp_min_c) / 2 < 20  then '4. 10 to 20'
        when (w.temp_max_c + w.temp_min_c) / 2 >= 20 then '5. 20 and above'
    end                                                         as temp_band,

    coalesce(d.total_contacts, 0)                               as total_contacts,
    coalesce(d.service_requests, 0)                             as service_requests,
    coalesce(d.complaints, 0)                                   as complaints,
    coalesce(d.comments, 0)                                     as comments,
    coalesce(d.information_requests, 0)                         as information_requests
from weather w
left join daily d
    on d.request_date = w.weather_date
where w.weather_date between (select min(request_date) from daily)
                         and (select max(request_date) from daily)