-- Returns any day and activity that appears more than once.
select calendar_date, activity_name, count(*) as row_count
from {{ ref('fct_daily_activity_weather') }}
group by calendar_date, activity_name
having count(*) > 1
