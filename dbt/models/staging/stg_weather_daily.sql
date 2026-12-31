-- One row per day of Montréal weather (already typed by the loader).

select
    weather_date,
    temp_max_c,
    temp_min_c,
    precipitation_mm,
    rain_mm,
    snowfall_cm
from {{ source('weather', 'weather_daily') }}
