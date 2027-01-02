# Phase 2 OPSD evidence — 2026-12-01

## Run identity and evidence boundary

- Workflow: [OPSD public regional forecast backtest #46578729078](https://github.com/HaochuanLin/islandOS/actions/runs/46578729078)
- Evaluated code HEAD: `0f8033002e023c4c07303c04578c478c0a2c5712` (interval-score implementation and OPSD validator)
- Follow-up planner-grid validation: `1706965d47de318a2546f6b698c2e22842b7e853`, covered by PR test run on `16dbf80b7ffea7b8fbcea28e25d6e55606f846a5`
- Workflow result: success; full Python suite before regional backtests succeeded; AT and DE_LU jobs both succeeded.
- Source: Open Power System Data, Time series package 2020-10-06.
- Source CSV SHA-256 (both artifacts): `6a7f2bc571314cbf9c321cc03437691cd4be95c3a6f075e60ff99e8035c704c8`
- Selected observations: 8,734 contiguous hourly observations per region.
- Evidence class: public historical regional aggregate. These are not facility/site telemetry; synthetic=false, site_telemetry=false, customer_savings_claimed=false.

| Region | UTC window | Selected-history SHA-256 | Artifact ZIP SHA-256 |
|---|---|---|---|
| AT | [2015-03-29 04:00, 2016-03-27 02:00) | `56bfbc81fb97094a435cb0ba612f0fe70bcf1a369ef1a903977891f50432fcd5` | `23a19efadce0851e824bebab13256226ebb44cf834d246009437f9140e6ba459` |
| DE_LU | [2019-03-31 04:00, 2020-03-29 02:00) | `ddbb3bf3c8679137c38afdcc1329708b911fced44787266ed5ca4da57931bfb3` | `5d153d1acf150b5736c789ec5c464382125e88e28507d826a4ecbda6bcae6d03` |

The ZIP digests above were recomputed from the downloaded artifacts and match the GitHub artifact digests. Each artifact contains `report.json`, `window.json`, `source.sha256`, and `summary.md`.

## Canonical final 168-hour holdout

WAPE and coverage are reported from the untouched final chronological holdout. The interval score is in the signal's own unit; it is not comparable across different signals.

| Region | Signal | Selected model | WAPE | Band coverage | Mean interval score |
|---|---|---|---:|---:|---:|
| AT | Load (kW) | Seasonal Naive | 12.36% | 98.81% (166/168) | 3.80626e6 kW |
| AT | Solar (kW) | Seasonal Naive | 12.87% | 95.83% (161/168) | 113,851 kW |
| AT | Wind (kW) | Ridge autoregressive | 61.83% | 97.02% (163/168) | 1.39168e6 kW |
| AT | Price (EUR/kWh) | Seasonal Naive | 18.61% | 100.00% (168/168) | 0.034 EUR/kWh |
| DE_LU | Load (kW) | Seasonal Naive | 9.02% | 100.00% (168/168) | 2.9198e7 kW |
| DE_LU | Solar (kW) | Seasonal Naive | 57.49% | 63.69% (107/168) | 6.66391e7 kW |
| DE_LU | Wind (kW) | Recent Mean | 51.44% | 93.45% (157/168) | 3.62372e7 kW |
| DE_LU | Price (EUR/kWh) | Ridge autoregressive | 75.17% | 91.07% (153/168) | 0.0753827 EUR/kWh |

## Seasonal coverage stability

Each seasonal row is a separate 168-hour walk-forward holdout. The model-selection history ends before that window; earlier seasonal windows may become history for later windows. The separate final chronological holdout is not reused.

| Region | Signal | Lowest seasonal coverage | Season | Selected model in that window |
|---|---|---:|---|---|
| AT | Load | 77.38% | Spring 2015 | Seasonal Naive |
| AT | Solar | 84.52% | Winter 2016 | Seasonal Naive |
| AT | Wind | 36.31% | Summer 2015 | Recent Mean |
| AT | Price | 60.71% | Autumn 2015 | Seasonal Naive |
| DE_LU | Load | 95.24% | Spring 2019 | Seasonal Naive |
| DE_LU | Solar | 90.48% | Spring 2019 | Seasonal Naive |
| DE_LU | Wind | 49.40% | Winter 2020 | Recent Mean |
| DE_LU | Price | 33.33% | Winter 2020 | Seasonal Naive |

The final holdout can look well covered while seasonal windows expose substantial under-coverage. Examples include AT wind (36.31% in summer 2015), AT price (60.71% in autumn 2015), DE_LU wind (49.40% in winter 2020), and DE_LU price (33.33% in winter 2020). DE_LU solar is also weak on the final holdout at 63.69%.

This is a material Phase 2 finding: the current empirical bands are not reliable enough to be treated as risk guarantees across seasons. A future optimizer must not interpret them as calibrated probabilities or use a nominal 90% label as an assurance of 90% coverage.

## Lead-time coverage inside seasonal holdouts

The lowest observed lead-time bucket coverage across the four seasonal windows for each region/signal is:

| Region | Signal | Lowest seasonal bucket coverage | Season | Lead-time bucket |
|---|---|---:|---|---|
| AT | Load | 64.58% | Spring 2015 | 25–72 h |
| AT | Solar | 75.00% | Winter 2016 | 1–24 h |
| AT | Wind | 33.33% | Summer 2015 | 1–24 h |
| AT | Price | 36.46% | Autumn 2015 | 73–168 h |
| DE_LU | Load | 89.58% | Spring 2019 | 25–72 h |
| DE_LU | Solar | 75.00% | Winter 2020 | 1–24 h |
| DE_LU | Wind | 25.00% | Autumn 2019 | 25–72 h |
| DE_LU | Price | 22.92% | Winter 2020 | 25–72 h |

The weakest cases are not confined to the longest lead times: AT wind falls to 33.33% in the first 24 hours of its summer window, while DE_LU wind and price fall to 25.00% and 22.92% respectively in the 25–72 hour bucket. A single 168-hour aggregate therefore hides both seasonal and lead-specific risk. These values are descriptive empirical coverage on 24-, 48-, or 96-sample buckets, not stable probability estimates.

## Interval-score definition

The OPSD report now adds a Winkler-style interval score:

`score_i = (upper_i - lower_i) + 2/(1 - nominal) \times miss_distance_i`

where `miss_distance` is zero inside the interval, `lower - actual` below it, or `actual - upper` above it. The report includes the mean score overall and for the 1–24, 25–72, and 73+ hour lead buckets. It makes the interval-width/under-coverage trade-off visible. It is descriptive only: the bands are empirical and reuse pre-holdout rolling-origin residuals, so this score does not make them independently calibrated or probabilistic.

The score-only code change did not change the selected models, final-holdout coverage counts, directional miss counts, or mean interval widths in either region. AT wind's floating-point MAE/RMSE/Bias values differed only at negligible sub-nanounit rounding levels between runs; the public source and selected windows were identical.

## Verification

- OPSD workflow #46578729078: success.
- Its pre-backtest full Python suite: 1,718 passed, 4 skipped, 135 warnings, 589 subtests passed.
- PR Python workflow on later HEAD `16dbf80`: 1,728 passed, 4 skipped, 155 warnings, 589 subtests passed.
- All seven PR checks on `16dbf80`: success.
- The interval-score validator checked finite/non-negative widths and scores, exact miss counts, continuous lead-time buckets, and weighted consistency between overall and bucket summaries.
- The planner contract now rejects non-hourly target grids and naive timestamps before UTC conversion.

## Interpretation and next gate

These results are reproducible public-history engineering evidence, not a site validation, customer deployment, operating-cost reduction, reliability improvement, or water-production result. The very large WAPE and seasonal under-coverage for several signals should remain visible rather than being hidden by annual averages.

Next Phase 2 priorities:

1. Design a calibration split or rolling calibration protocol whose folds are disjoint from model-selection folds; preserve the final holdout as untouched.
2. Evaluate any calibrated bands on the same seasonal and lead-time buckets, with coverage and interval score reported side by side.
3. Test candidate stability and signed-bias drift by season before any promotion policy.
4. Keep the planner contract strict on UTC hourly alignment, units, signal allow-list, provenance, bounds, and digests. Do not implement a forecast-driven closed loop or claim optimizer savings until the typed adapter and economic comparison are independently tested.
