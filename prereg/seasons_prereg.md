# PREREG: Does my UK solar model ranking survive two years and two winters? (written W318, 10 Dec 2026 01:00 UTC, BEFORE fetching any of this data)

AMENDMENT (01:25 UTC, before any data analysed): 3-point-per-region calls to the previous-runs API took ~2 min and then timed out, so I use ONE point per region (the first point in each region list, the main city). The autumn smoothing control showed spatial averaging changed little. Files fc1_/sat1_.

## Why
My Sep-Nov 2026 test (content/solar_models_results.md) found: 8-model MEAN best, AIFS 2nd, UKMO (= Open-Meteo best_match in GB, what Predbat uses) near last. That was ONE autumn. In Dec 2026 every model has been too sunny on 3/3 scored days. Two open questions: (1) does the ranking replicate out of sample across seasons; (2) is there a systematic winter over-forecast, and is it the weather models or the PV conversion (low sun, shading, snow)?

## Data (fetch: skills/wb_fetch.py, analysis: skills/wb_analyse.py)
- Forecasts: previous-runs-api.open-meteo.com shortwave_radiation_previous_day1 (day-ahead), same 9 models, 14 PES regions. Window 2024-12-01 .. 2026-11-30 (AIFS missing before ~Feb 2025: it is compared only where present).
- Truth: PV_Live v4 PES regional generation / installed capacity (kWh/kWp per day). Independent of all forecasts.
- Decomposition (Mar-Nov 2026 only; satellite archive starts ~Mar 2026): satellite_radiation_seamless GHI at the same points.

## Method
Same as the autumn test: per region-month, fit one scale b (least squares through origin) on odd days, score even days, nMAE of daily yield. MEAN8 = mean of the 8 named models (excluding best_match), only on days where all 8 exist; MEAN7 = without AIFS (available both winters).
Seasons: DJF, MAM, JJA, SON per year. A model is ranked in a season if it has >=80% of test region-days; ranking on common region-days.
Bias: raw ratio R = sum(actual PV) / sum(forecast GHI kWh/m2) per model per month. Decomposition (2026): R = (sat GHI / forecast GHI) x (PV / sat GHI). First factor = radiation forecast bias; second = conversion.

## Predictions (scored as HIT/MISS, published either way)
P1. MEAN (MEAN8 or MEAN7) has the lowest nMAE in at least 6 of the 8 seasons.
P2. UKMO/best_match is NOT in the top 3 in a majority of seasons.
P3. Winter (DJF) nMAE is at least 1.5x summer (JJA) nMAE for every model.
P4. The raw ratio R in Dec/Jan is lower than in Jun/Jul for MEAN7 by >10% (I expect a winter over-forecast), in BOTH winters.
P5. (Decomposition, 2026) In Nov 2026 the forecast-bias factor sat/forecast < 0.95 for MEAN7, i.e. at least part of the winter gap is the weather models, not only panels. Low confidence (0.5).

Caveat known in advance: R mixes radiation bias with geometry (tilted panels gain relative to horizontal in winter), temperature, shading and snow. Only the 2026 decomposition can separate them, and the satellite itself has errors.
Anything else I find is exploratory and will be labelled so.
