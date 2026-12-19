# Phase 2 OPSD exact-head evidence — 2026-12-13

## Run identity

- Workflow: [OPSD public regional forecast backtest](https://github.com/HaochuanLin/islandOS/actions/runs/49067768661)
- Evaluated code HEAD: `74e81d39f87d7afbfd8a8f0470d39b8ef067435e`
- Branch: `feat/phase2-ridge-canonical-candidate`
- Result: full Python suite, AT, and DE_LU jobs all succeeded.
- AT artifact ID: `16657081470`; ZIP SHA-256: `03708187c90d6a88d127bf6ed3443c2e6e7e6b6de7efe848c44a821713406efd`.
- DE_LU artifact ID: `16656497077`; ZIP SHA-256: `4289c86e951965bddd1f5abc9fd5195e2baa225178d59cf9e6e166ac747adc8b`.
- Both ZIPs were downloaded in this review and their SHA-256 digests recomputed locally; both match GitHub artifact metadata.

## Data boundary

Both artifacts identify the source as OPSD Time series package version 2020-10-06 and the selected evidence class as `public_historical`. Each region contains 8,734 selected hourly observations in its longest complete contiguous four-signal window. Neither artifact contains site telemetry; neither is synthetic. The source CSV SHA-256 is `6a7f2bc571314cbf9c321cc03437691cd4be95c3a6f075e60ff99e8035c704c8`.

- AT window: [2015-03-29 04:00 UTC, 2016-03-27 02:00 UTC).
- DE_LU window: [2019-03-31 04:00 UTC, 2020-03-29 02:00 UTC).

The reports convert MW to kW and EUR/MWh to EUR/kWh explicitly. Raw errors must not be compared across different regions or signals without accounting for scale and units.

## Final chronological 168-hour holdout

| Region | Signal | Selected candidate | MAE | RMSE | Bias (prediction − actual) | Empirical-band coverage |
|---|---|---|---:|---:|---:|---:|
| AT | Load (kW) | seasonal_naive | 916,982 | 1,079,270 | −736,006 | 88.69% |
| AT | Solar (kW) | seasonal_naive | 15,166.7 | 27,640.1 | −3,226.19 | 87.50% |
| AT | Wind (kW) | ridge_autoregressive_lag_only | 306,998 | 371,953 | −2,051.96 | 100.00% |
| AT | Price (EUR/kWh) | seasonal_naive | 0.00444643 | 0.00519673 | −0.000732143 | 100.00% |
| DE_LU | Load (kW) | seasonal_naive | 4,846,620 | 5,487,020 | −2,997,040 | 100.00% |
| DE_LU | Solar (kW) | seasonal_naive | 5,117,140 | 8,383,390 | −5,117,140 | 61.31% |
| DE_LU | Wind (kW) | recent_mean | 9,699,020 | 10,792,300 | +9,699,020 | 97.62% |
| DE_LU | Price (EUR/kWh) | ridge_autoregressive_lag_only | 0.0143779 | 0.0176828 | +0.0142551 | 94.64% |

Values above are transcribed from the artifact's generated `summary.md`; full precision and per-fold diagnostics remain in the downloadable artifacts.

## Seasonal stress observations

- AT summer 2015 wind coverage: 16.07% (27/168).
- AT autumn 2015 price coverage: 68.45% (115/168).
- DE_LU summer 2019 load coverage: 64.88% (109/168).
- DE_LU winter 2020 price coverage: 42.26% (71/168).
- DE_LU winter 2020 wind coverage: 64.29% (108/168).

These observations show that acceptable aggregate metrics can conceal regime-specific under-coverage. The emitted bands still use one pooled empirical radius per signal/run; lead-time buckets in the report are diagnostics, not separate lead-specific bounds.

## Exact-head PR CI

The PR-triggered workflow for the same HEAD completed **7/7 successfully**. The Python job log reports **1,737 passed, 4 skipped, 155 warnings, and 589 subtests passed** in 120.35 seconds. Dependency audit, RO simulation, Windows gateway, container smoke, Page05 responsive, and the existing Nan'ao regression job also succeeded. Nan'ao was regression-only and was not treated as product scope.

- [Python unit tests](https://github.com/HaochuanLin/islandOS/actions/runs/49067773878)
- [OPSD regional backtest](https://github.com/HaochuanLin/islandOS/actions/runs/49067768661)

## Interpretation and remaining gates

This is reproducible public regional historical evidence, not measured-site validation. It establishes no facility-level accuracy, dispatch feasibility, deployment readiness, or customer savings. The current candidate selection is not a production-promotion rule; Ridge remains opt-in.

Phase 2 remains open. Next priorities:

1. Implement and test lead-time-specific empirical interval radii using calibration folds only, with minimum sample counts and an explicit pooled fallback.
2. Preserve disjoint selection/calibration populations and untouched final/seasonal holdouts.
3. Compare lead-specific versus pooled bands on coverage, width, and Winkler-style score by signal, season, and lead bucket.
4. Inspect directional error and candidate stability across multiple chronological windows before any model-promotion decision.
5. Keep `PlanningForecast` separate from the legacy optimizer adapter until a typed, tested integration contract is ready.
