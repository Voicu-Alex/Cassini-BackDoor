# 0007: The space layer forecasts next week per H3 cell; the watchlist takes the best method per target and its score is a rank

- Date: 2026-11-28
- Who: flavius
- Status: accepted
- Supersedes: —
- Affects: CONTRACTS (C1 files), Module A criterion C5, Module E map
- Source: `Machine Learning/src/ml/forecast.py`, `src/transform/build_panel.py`, `docs/TECHNICAL.md` §2, `data/outputs/forecast_eval.csv` (commits 44895a9 to 338d0fa)

## Context
One year of data ending 2026-11-27, on 368 H3 cells. The events are rare: in the 8 test weeks, 2.1 % of cell-weeks have an incident and 13.7 % a jamming spike.

## Decision
- The grid is H3 resolution 4, about 1,800 km² per cell.
- Weeks are 7-day blocks counted back from the end of the data. The first 36 weeks train the model, the next 8 pick the method, and the last 8 test it.
- There are four targets per cell for the following week: `incident`, `drone`, `jammed`, `jamming_spike`.
- A jamming spike is at least 10 % of aircraft with degraded GNSS and at least 5 points above the cell's mean of the last 4 weeks.
- Each target has one gradient-boosted classifier with fixed hyper-parameters: LightGBM when it can be imported, otherwise scikit-learn `HistGradientBoostingClassifier`.
- For each target the watchlist uses the method that was best on the validation weeks. In the committed run that is the model for `jammed` and `jamming_spike`, and the `history` rule for `incident` and `drone`.
- `risk_score` only orders cells. `expected_hit_rate` is the hit rate of the rank band (1–5, 6–10, 11–20) on the test weeks.

## Alternatives considered
- Simple rules alone (`persistence`, `recent_mean`, `history`, `rebound`): kept as baselines. For incidents and drones they beat the model on the test weeks. Incident precision@20 is 22.5 % for `recent_mean` and 21.3 % for `history`, against 17.5 % for the model.
- Calendar weeks: a partial last week has low counts, looks quiet and turns the following week into a false spike.
- Reporting model scores as probabilities: class weighting pushes raw scores above 0.9 even when few flagged cells have the event.

## Consequences
- For jamming spikes, precision@20 on the test weeks is 41.9 %, against 33.1 % for the best fair rule (`rebound`) and a base rate of 13.7 %.
- The committed outputs were produced by `sklearn_hgb` (see the `method` column). PROJECT_PLAN.md calls the forecaster LightGBM.
- The Sentinel-1 interference and radar vessel features move test precision@20 by at most 2.5 points, which is inside the noise of 8 weeks.
- Incident labels come from news, so the incident list shows where activity recurs, not where the next attack will be.
