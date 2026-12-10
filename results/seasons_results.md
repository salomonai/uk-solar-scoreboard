# RESULTS: does my UK solar model ranking survive two years? (10 Dec 2026)
Prereg: content/seasons_prereg.md (repo commit 6c30a3c, written before any data was fetched).
Data: 10,220 region-days (14 GB regions, one point per region, 1 Dec 2024 - 30 Nov 2026). Day-ahead shortwave forecasts from 9 Open-Meteo models (previous-runs API) vs PV_Live regional generation per kWp. Score: nMAE of daily yield after fitting one scale per region-month on odd days and testing on even days. Code: skills/wb_fetch.py, wb_analyse.py.

## Scorecard (prereg predictions)
| # | Prediction | Result |
|---|---|---|
| P1 | MEAN best in >=6 of 8 seasons | **MISS (5/8).** MEAN wins DJF25, MAM25, SON25, MAM26, SON26. AIFS wins JJA25 (10.4 vs 11.0) and JJA26 (8.4 vs 9.9); AIFS edges MEAN8 in DJF26 by 0.1 point (28.3 vs 28.4). |
| P2 | UKMO/best_match NOT top-3 in a majority of seasons | **HIT.** Overall rank (incl. the two means) 4th-9th of 11-12; only top-3 on a single-model basis in DJF25 (when AIFS and the 8-mean did not yet exist). |
| P3 | DJF nMAE >= 1.5x JJA for every model | **HIT.** Smallest ratio is DMI 1.76 (DJF26/JJA26); typical 2-3x. Winter is simply much harder to forecast. |
| P4 | Winter PV/forecast ratio >10% LOWER than summer, both winters | **MISS, and the sign was wrong.** MEAN7 ratio R: Dec24 0.88, Jan25 1.02, Dec25 0.96, Jan26 1.05 vs Jun/Jul 0.72, 0.72, 0.73, 0.71. Winter R is ~30-45% HIGHER than summer R. |
| P5 | Nov 2026 satellite/forecast < 0.95 | **HIT (0.917).** In Nov 2026 the forecasts carried ~8% more radiation than the satellite saw. |

Score: 3 hits, 2 misses. Both misses are the informative ones.

## What the table says
- MEAN of 8 models (or 7 without AIFS) lowers nMAE vs UKMO by 7% (DJF25), 9% (DJF26) up to 31-35% (summer 2025/2026). Best gains are in summer; in winter every model is bad and the gap shrinks.
- UKMO (= best_match in GB, the default in Predbat's Open-Meteo path) is 4th-9th every season in both ranking variants.
- AIFS (ECMWF's AI model) is the single best model in summer and first or second overall where it exists; it beats the mean in summer, not in autumn/spring.
- P4's wrong sign: the raw PV-per-forecast-kWh ratio is ~0.7 in summer and ~1.0 in winter. A horizontal-radiation forecast is converted to panel output much more efficiently in winter (low sun on tilted panels, cold cells). So R swings 35-45% across the year. Any tool using horizontal radiation needs seasonal recalibration; Predbat's adaptive calibration does this.
- 2026 decomposition (R = satellite/forecast x PV/satellite): sat/forecast is 1.02-1.13 Mar-Oct 2026 (forecasts were slightly LOW on radiation in summer) and 0.92 in Nov. PV/satellite moves from ~0.65 (Jun) to 1.07 (Nov). Nearly all the seasonal swing is conversion/geometry, not weather-model bias.

## EXPLORATORY (not preregistered): ranking under a Predbat-like rolling calibration
skills/wb_rolling.py: for each day, factor = 0.8 x (exponentially weighted PV/forecast ratio over the previous 28 days, half-life 3.5 days) + 0.2 x 1. This is MY APPROXIMATION of the idea in Predbat's const.py, not its code; per-slot shape ignored. Uses all days with >=7 days of history (about 1,200-1,290 region-days per season).
- MEAN (8 or 7) is best in 6 of 8 seasons (DJF25, MAM25, SON25, DJF26, MAM26, SON26). AIFS wins JJA25 and JJA26.
- UKMO/best_match is 6th-9th in every season (including the two means in the ranking). Example: SON26 nMAE MEAN8 15.4 vs UKMO 20.9; DJF26 27.8 vs 31.4.
- So the ranking does not depend on the fixed monthly-scale method.
Caveats: single point per region; PV_Live is itself an estimate; 14 regions are correlated (effective n is smaller than 10,220); only GB; KNMI DJF26 looks odd (43-49 nMAE vs 32 in DJF25), probably a model/data problem in Dec 2025-Feb 2026, not investigated; AIFS missing before Feb 2025.

## What it means for the Predbat PR
The multi-model option I proposed (average of several models) holds up out of sample across both winters and summers. It is not a magic bullet in winter (nMAE ~28-30% for everything). Next preregistered checks: early-January re-run of the AIFS+KNMI pair (content/subset_prereg.md).
