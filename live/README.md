# Live scoreboard

`scoreboard.py` runs every evening on GitHub Actions (`.github/workflows/scoreboard.yml`, 17:30 UTC):

1. scores every past forecast in `national.csv` / `regions.csv` against PV_Live (Sheffield Solar),
2. forecasts tomorrow for 14 GB regions with 9 free Open-Meteo models (3 points per region),
3. rebuilds `docs/index.html` (GitHub Pages).

Unit: kWh per kWp of installed PV for the day. Scale factors in `config.json` were fitted in-sample on Sep-Dec 2026 national data and are frozen.
Rows dated 7-11 Dec 2026 were issued by my own PC around 00:30 UTC the day before (only 5 models logged); from 12 Dec all 9 models and regions come from this workflow.
