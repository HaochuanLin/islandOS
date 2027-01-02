# Phase 2 — OPSD public-history evidence (2026-11-28)

## Scope and provenance

The regional workflow completed successfully on commit
`949737effece4af80fa6ba3c62e9b4c91f9bf072` in
[GitHub Actions run 46108653053](https://github.com/HaochuanLin/islandOS/actions/runs/46108653053).

- Source: Open Power System Data, Time series package, version 2020-10-06.
- Source CSV SHA-256: `6a7f2bc571314cbf9c321cc03437691cd4be95c3a6f075e60ff99e8035c704c8`.
- Both regional jobs selected 8,734 complete contiguous hourly observations.
- AT window: `2015-03-29T04:00:00Z` to `2016-03-27T02:00:00Z` (end exclusive); history SHA-256: `56bfbc81fb97094a435cb0ba612f0fe70bcf1a369ef1a903977891f50432fcd5`.
- DE_LU window: `2019-03-31T04:00:00Z` to `2020-03-29T02:00:00Z` (end exclusive); history SHA-256: `ddbb3bf3c8679137c38afdcc1329708b911fced44787266ed5ca4da57931bfb3`.
- Both reports identify the evidence as public historical regional aggregates, with `site_telemetry=false`, `synthetic=false`, and `customer_savings_claimed=false`.

The two regions use different historical years and different system scales. AT uses
`AT_wind_onshore_generation_actual`; DE_LU uses
`DE_LU_wind_generation_actual`. Their wind metrics are not directly comparable.

## Canonical final 168-hour holdout

Metrics are in the canonical units recorded by the report. Bias is prediction
minus actual; positive bias means over-forecasting.

| Region | Signal | Selected model | MAE | RMSE | Bias | WAPE |
|---|---|---|---:|---:|---:|---:|
| AT | Load (kW) | seasonal_naive | 916,982 | 1,079,269 | -736,006 | 12.36% |
| AT | Solar (kW) | seasonal_naive | 15,167 | 27,640 | -3,226 | 12.87% |
| AT | Wind (kW) | ridge_autoregressive_lag_only | 306,998 | 371,953 | -2,052 | 61.83% |
| AT | Price (EUR/kWh) | seasonal_naive | 0.004446 | 0.005197 | -0.000732 | 18.61% |
| DE_LU | Load (kW) | seasonal_naive | 4,846,625 | 5,487,022 | -2,997,042 | 9.02% |
| DE_LU | Solar (kW) | seasonal_naive | 5,117,137 | 8,383,391 | -5,117,137 | 57.49% |
| DE_LU | Wind (kW) | recent_mean | 9,699,018 | 10,792,348 | +9,699,018 | 51.44% |
| DE_LU | Price (EUR/kWh) | ridge_autoregressive_lag_only | 0.014378 | 0.017683 | +0.014255 | 75.17% |

## Seasonal stability observations

The seasonal holdouts use separate 168-hour blocks. Each block's model selection
uses only the history before that block; earlier seasonal blocks may become
history for later windows.

- AT load, solar and price selected seasonal-naive in all four seasonal windows.
  Wind selected Ridge in spring, autumn and winter, but recent-mean in summer.
  AT summer wind WAPE was 273.70%; Ridge was not a stable win across all seasons.
- DE_LU load and solar selected seasonal-naive in all four seasonal windows.
  Price selected Ridge in spring and summer, then seasonal-naive in autumn and
  winter; winter price WAPE was 107.85%.
- DE_LU wind selected recent-mean in spring, summer and winter, and persistence
  in autumn. Seasonal WAPE ranged from 47.20% to 79.26%; autumn and winter also
  showed large positive signed bias.

These results support keeping Ridge opt-in. They do not support automatic model
promotion. Some signal/season combinations have large errors and directional
bias, which must be treated as a forecast-risk warning rather than hidden by an
annual aggregate score.

## Evidence artifacts

- [AT artifact](https://github.com/HaochuanLin/islandOS/actions/runs/46108653053/artifacts/15248259384)
  — ZIP SHA-256: `ab371225d0aeb8dc348ab46036e2a06da8db1a544efd99db680a227d66efbaa4`.
- [DE_LU artifact](https://github.com/HaochuanLin/islandOS/actions/runs/46108653053/artifacts/15248586698)
  — ZIP SHA-256: `ef074e39023298007925cba3dd55b4dd6744e1945085b6c37c1811729b97be80`.

Both artifacts were downloaded and their ZIP SHA-256 digests independently
matched the workflow upload digests. Each contains `report.json`,
`window.json`, `source.sha256`, and `summary.md`.

The workflow's full Python suite passed on this code head:
**1,713 passed, 4 skipped, 135 warnings, and 589 subtests passed**.

## Limitations and next gate

- These are country/control-area/bidding-zone aggregates, not facility or
  microgrid telemetry.
- The regions have different years, scales, and wind source fields.
- The Ridge candidate is univariate and lag-only; it does not learn cross-signal,
  weather, calendar, or market effects.
- The final and seasonal holdouts are historical evaluation windows within one
  regional series, not independent sites or proof of future performance.
- No site accuracy, dispatch feasibility, deployment readiness, or customer
  savings is established.

The 2026-11-28 artifacts predate the independent interval-coverage diagnostics
added in the subsequent Phase 2 change. Do not infer interval coverage from
these older artifacts. The next run must regenerate both regional artifacts and
inspect overall and lead-time-bucket coverage on untouched final and seasonal
holdouts. Until a separate calibration procedure is implemented and tested, the
bounds remain descriptive empirical bands, not calibrated probabilistic
intervals.
