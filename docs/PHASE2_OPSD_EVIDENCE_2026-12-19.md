# Phase 2 exact-head verification — 2026-12-19

## Revision and scope

- Evaluated branch revision: `7d091da155955e96d2658a4cf72a7d5f6fcd5494`
- Branch: `feat/phase2-ridge-canonical-candidate`
- PR: [#377](https://github.com/HaochuanLin/islandOS/pull/377), still Draft.
- This report records CI and public historical regional evaluation only. It does not claim measured-site accuracy, dispatch feasibility, or customer savings.

## PR-triggered CI

All 7 workflows completed successfully for this exact head:

- Python unit tests
- Python dependency audit
- RO simulation tests
- Windows telemetry gateway
- Container web smoke
- Page05 responsive layout
- Existing Nan'ao regression (regression-only; not product scope)

The Python job ran dependency-lock coverage checks, `pip check`, `compileall`, and the complete pytest suite:

- **1,737 passed**
- **4 skipped**
- **155 warnings**
- **589 subtests passed**
- Python 3.11; pytest runtime 117.38 seconds.

[Python unit-test run](https://github.com/HaochuanLin/islandOS/actions/runs/50440335447)

## OPSD public historical regional evaluation

Push-triggered workflow [#50440330116](https://github.com/HaochuanLin/islandOS/actions/runs/50440330116) completed successfully on the same exact head. The full Python suite and both regional jobs passed. Both regional jobs downloaded official OPSD history, selected a contiguous complete four-signal window, ran rolling-origin evaluation, validated provenance/common-fold/report metrics, and uploaded evidence.

### Artifacts

| Region | Artifact ID | Size | GitHub upload SHA-256 |
|---|---:|---:|---|
| AT | 17289894689 | 506,859 bytes | `7f9b29e28aaa717e265c1279c521b137892947eeded88fa17d8c669afd46e09c` |
| DE_LU | 17290077116 | 537,696 bytes | `7c7185b30510af331854c5e3c9aa487f6f3d29307686386c79f2cef330d62cb4` |

These are the upload digests reported by GitHub Actions; they are not represented here as independently recomputed download hashes.

### Final chronological 168-hour holdout

| Region | Signal | Selected model | MAE | RMSE | Bias (prediction − actual) | Pooled-band coverage |
|---|---|---|---:|---:|---:|---:|
| AT | Load | Seasonal Naive | 916,982 kW | 1,079,270 kW | −736,006 kW | 88.69% (149/168) |
| AT | Solar | Seasonal Naive | 15,166.7 kW | 27,640.1 kW | −3,226.19 kW | 87.50% (147/168) |
| AT | Wind | Ridge lag-only | 306,998 kW | 371,953 kW | −2,051.96 kW | 100.00% (168/168) |
| AT | Price | Seasonal Naive | 0.00444643 EUR/kWh | 0.00519673 EUR/kWh | −0.000732143 EUR/kWh | 100.00% (168/168) |
| DE_LU | Load | Seasonal Naive | 4,846,620 kW | 5,487,020 kW | −2,997,040 kW | 100.00% (168/168) |
| DE_LU | Solar | Seasonal Naive | 5,117,140 kW | 8,383,390 kW | −5,117,140 kW | 61.31% (103/168) |
| DE_LU | Wind | Recent Mean | 9,699,020 kW | 10,792,300 kW | 9,699,020 kW | 97.62% (164/168) |
| DE_LU | Price | Ridge lag-only | 0.0143779 EUR/kWh | 0.0176828 EUR/kWh | 0.0142551 EUR/kWh | 94.64% (159/168) |

### Seasonal stress observations

Each row below is a separate 168-hour walk-forward holdout, with selection using only pre-window history and with the final chronological holdout excluded.

| Region | Season | Signal | Coverage |
|---|---|---|---:|
| AT | Summer 2015 | Wind | 16.07% (27/168) |
| AT | Autumn 2015 | Price | 68.45% (115/168) |
| DE_LU | Summer 2019 | Load | 64.88% (109/168) |
| DE_LU | Winter 2020 | Price | 42.26% (71/168) |
| DE_LU | Winter 2020 | Wind | 64.29% (108/168) |

These results demonstrate material regime/season sensitivity in the current pooled empirical bands. Coverage is descriptive observed coverage, not a probability guarantee. Raw errors and interval scores must only be compared within the same signal, unit, nominal level, and evaluation population.

## Data provenance and limitations

The evaluated signal provenance is `public_historical`. OPSD country/control-area/bidding-zone aggregates are not facility or microgrid telemetry. The run reports no site telemetry, no synthetic input for these regional backtests, and no customer savings claim. The Ridge candidate is univariate lag-only and remains opt-in; it does not use weather, market, calendar, or cross-signal covariates.

The emitted interval bounds still use one pooled empirical radius per signal and forecast run. The 1–24 / 25–72 / 73+ hour buckets in diagnostics do not make the emitted bounds lead-time-specific.

## Remaining Phase 2 gate

Implement a separate lead-time-aware interval experiment using calibration folds only:

1. Estimate radii for 1–24, 25–72, and 73+ hour buckets without using final or seasonal holdout actuals.
2. Define and test a minimum sample count for each bucket.
3. Fall back explicitly to the pooled calibration radius when a bucket is sparse, and record radius, count, and fallback reason.
4. Preserve separation among candidate-selection folds, calibration folds, and untouched evaluation windows.
5. Compare the experiment with the pooled baseline using coverage, mean width, and Winkler-style score by signal, season, and lead-time bucket.

Keep PR #377 Draft until the implementation, regression tests, and regenerated AT / DE_LU artifacts are reviewed. Do not promote empirical coverage into a probabilistic guarantee or public aggregate results into site-performance or savings claims.
