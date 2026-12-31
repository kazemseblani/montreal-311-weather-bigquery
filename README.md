# Montréal 311 and weather on BigQuery

![CI](https://github.com/kazemseblani/montreal-311-weather-bigquery/actions/workflows/ci.yml/badge.svg)

Does weather drive demand for Montréal's 311 service? This project loads 3.3 million 311 contacts and five years of daily weather into BigQuery, models them with dbt, and answers the question in a Looker Studio dashboard.

**[Open the dashboard](https://datastudio.google.com/reporting/b0d16203-b8f1-4f73-82db-8cb44be07021)** (Looker Studio, reading the dbt marts in BigQuery)

![Dashboard page 1: does weather drive 311 demand?](docs/images/dashboard-1.png)

![Dashboard page 2: which services react to the weather?](docs/images/dashboard-2.png)

## Key findings (311 data through 19 Dec 2026)

**Total daily volume barely moves with the weather.** Raw averages suggest snow days are quiet (about 13% fewer weekday contacts), but that is seasonality: snow falls in the quietest months. Comparing each weekday with the weekday average of its own year and month removes most of it:

| Weekday type | Days | Contacts, % of month average |
|---|---|---|
| Snow day | 117 | 99.4 |
| Rain day | 414 | 99.0 |
| Freezing day | 227 | 99.6 |
| Hot day (30 °C and above) | 25 | 100.5 |
| Typical day (no flag) | | about 100 |

**Individual services do react.** Same method, per activity (weekdays, months where the activity averages at least 5 contacts a day):

- Snow clearing (*Opération déneigement*) runs about 34% above normal on snow days, which confirms the pipeline joins weather to requests correctly.
- Several outdoor services drop on snow days: potholes (79), pavement repair (80), public-space cleaning (82), illegal dumping (85). Snow cover hiding what residents would report is a plausible reason, but the data cannot say why.
- On hot days, recycling collection (131), sports and leisure (131) and waste collection (120) run above normal. This rests on only 25 weekday hot days (30 °C and above), which come in heat waves, so treat it as a lead, not an established effect.

## How it works

```mermaid
flowchart LR
    A[Open-Meteo archive API] --> B[Python loader<br/>incremental]
    C[Montréal 311 CSV] --> D[Python loader<br/>trim and replace]
    B --> E[(BigQuery<br/>weather_311)]
    D --> F[(BigQuery<br/>raw_311)]
    E --> G[dbt staging views]
    F --> G
    G --> H[dbt marts]
    H --> I[Looker Studio]
```

- **Weather** (`weather311.load`): fetches daily Montréal weather from Open-Meteo and appends only the days not yet loaded. It asks BigQuery for the latest loaded date, so a second run prints "Nothing to load".
- **311** (`weather311.load_311`): keeps the 9 columns the models need (street addresses are dropped), then replaces the raw table with a batch load job. Everything lands as text and dbt does the typing.
- **dbt** builds two staging views and four marts: daily contacts with weather, daily contacts by busy activity, and two small tables that hold the comparisons above.

## Testing

- 17 pytest tests for the loaders (date planning, response parsing, column trimming, odd CSV content). They run without any cloud account.
- 20 dbt data tests, including checks that the marts account for every staging row and that the weather values are physically plausible.
- GitHub Actions runs the pytest suite and `dbt parse` on every push.

## Status and limits

- Everything runs within BigQuery's free usage limits.
- CI does **not** build the models on BigQuery, because that needs a Google credential stored in GitHub. The dbt models were built and tested locally against BigQuery.
- Loads are run by hand. Nothing is scheduled.
- The comparisons are descriptive. I did not run significance tests, and the month average includes the flagged days, which shrinks every effect slightly toward 100.
- The snow, rain and hot thresholds (1 cm, 1 mm, 30 °C) are my choices and can be changed in `dbt/dbt_project.yml`.
- Weather comes from a single point in central Montréal. The 311 timestamps have no time zone in the source and are treated as local time.

## Run it yourself

Requires Python 3.10+, a Google Cloud project, and the [gcloud CLI](https://cloud.google.com/sdk/docs/install).

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[gcp,dev]" "dbt-bigquery>=1.10"
python -m pytest -v

gcloud auth application-default login
$env:GCP_PROJECT_ID = "your-project-id"

python -m weather311.load                                   # weather (run again to see "Nothing to load")
python -m weather311.load_311 --csv data\raw\requetes311.csv # 311 (download the CSV first, see below)

cd dbt
dbt build --profiles-dir .
```

Download "3-1-1 requests (2022 to date)" from the [Montréal open data portal](https://www.donneesquebec.ca/recherche/dataset/vmtl-requete-311) and save it as `data/raw/requetes311.csv`. Use `--dry-run` on either loader to test without touching BigQuery.

## Layout

```
src/weather311/    loaders (weather.py holds the logic, load.py and load_311.py the commands)
tests/             pytest tests
dbt/               staging views, marts and data tests
.github/workflows/ CI
```

## Data sources

- 311 requests: Contains data from the Ville de Montréal, [Demandes de services citoyennes (Requêtes 311)](https://www.donneesquebec.ca/recherche/dataset/vmtl-requete-311), licensed under CC-BY 4.0.
- Weather: [Open-Meteo](https://open-meteo.com/) historical weather API, licensed under CC BY 4.0.

Code is MIT-licensed.