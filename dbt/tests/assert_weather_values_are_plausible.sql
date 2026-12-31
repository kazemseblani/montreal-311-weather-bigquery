-- Returns the days that break basic physical rules.
select *
from {{ ref('stg_weather_daily') }}
where temp_max_c < temp_min_c
   or precipitation_mm < 0
   or rain_mm < 0
   or snowfall_cm < 0
