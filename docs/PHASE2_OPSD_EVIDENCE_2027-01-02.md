# Phase 2 OPSD evidence — 2027-01-02

## Reproducibility identity

- Repository: `HaochuanLin/islandOS`
- Branch: `feat/phase2-ridge-canonical-candidate`
- Exact evaluated HEAD: `0305b1fe3d2980afd728a9c6b227035f5ccd360c`
- OPSD workflow run: [53087529653](https://github.com/HaochuanLin/islandOS/actions/runs/53087529653)
- Full PR-check Python run: [53087534609](https://github.com/HaochuanLin/islandOS/actions/runs/53087534609)
- Dependency audit run: [53087534627](https://github.com/HaochuanLin/islandOS/actions/runs/53087534627)

Both regional jobs and the prerequisite full Python suite completed successfully. The two regional artifact ZIPs are identified by GitHub artifact digests:

| Region | Artifact ID | Artifact SHA-256 |
|---|---:|---|
| AT | 18379933627 | `a82e899236e072ca62d0626fd0b3b7750bb961cdbb8cd52b23e26a4d494a7457` |
| DE_LU | 18381335587 | `9e9a6dc0a72703ace5cd182bc7f2b80cbf736f6595ca1ac993529aaa34832765` |

Both reports identify the downloaded OPSD source CSV SHA-256 as
`6a7f2bc571314cbf9c321cc03437691cd4be95c3a6f075e60ff99e8035c704c8`.
The selected-history digest and exact window are recorded in each artifact's
`report.json` and `window.json`.

## Data scope

The workflow selected 8,734 complete contiguous hourly observations for each
region and evaluated four signals: load, solar, wind, and day-ahead price.
The source is OPSD public historical data. These are regional aggregates,
not facility telemetry, microgrid measurements, or independent customer sites.
The source CSV is shared; the selected windows and source columns differ by
region.

| Region | Selected window (UTC, end exclusive) |
|---|---|
| AT | 2015-03-29 04:00 to 2016-03-27 02:00 |
| DE_LU | 2019-03-31 04:00 to 2020-03-29 02:00 |

Each report includes one untouched final chronological 168-hour holdout and
four walk-forward seasonal 168-hour holdouts. The final holdout is excluded
from candidate selection, interval construction, and rolling-origin
evaluation. Seasonal windows are repeated temporal tests within one regional
series, not independent sites.

## Final chronological holdout results

MAE, RMSE, and bias are in each signal's native reported unit. Coverage is
the observed empirical coverage of the precomputed descriptive bounds on the
168-hour holdout; it is not a calibrated probability guarantee.

| Region | Signal | Selected candidate | MAE | RMSE | Bias (prediction − actual) | Holdout coverage |
|---|---|---|---:|---:|---:|---:|
| AT | load | seasonal_naive | 916,982.14 | 1,079,269.43 | -736,005.95 | 88.69% |
| AT | price | seasonal_naive | 0.004446 | 0.005197 | -0.000732 | 100.00% |
| AT | solar | seasonal_naive | 15,166.67 | 27,640.12 | -3,226.19 | 87.50% |
| AT | wind | ridge_autoregressive_lag_only | 306,997.95 | 371,953.31 | -2,051.96 | 100.00% |
| DE_LU | load | seasonal_naive | 4,846,625.00 | 5,487,022.38 | -2,997,041.67 | 100.00% |
| DE_LU | price | ridge_autoregressive_lag_only | 0.014378 | 0.017683 | 0.014255 | 94.64% |
| DE_LU | solar | seasonal_naive | 5,117,136.90 | 8,383,390.57 | -5,117,136.90 | 61.31% |
| DE_LU | wind | recent_mean | 9,699,017.86 | 10,792,347.60 | 9,699,017.86 | 97.62% |

Candidate selection is performed independently per signal using pre-holdout
chronological rolling-origin MAE at the requested horizon. Ridge is an
experimental lag-only candidate; its selection on AT wind and DE_LU price
does not establish general Ridge dominance. Seasonal naive and recent mean
remain selected for several other signals.

## Interval and seasonal interpretation

The current bounds are empirical descriptive error bands. The report's
holdout coverage and Winkler-style score evaluate those fixed bounds after
forecast generation; holdout actuals are not used to construct them. The
bounds are not independently lead-time calibrated and must not be described
as probabilistic guarantees.

The DE_LU solar final-holdout coverage of 61.31% is a material warning that
the existing pooled descriptive band can under-cover a signal. Seasonal
holdout coverage also varies by season and signal. These observations justify
the next Phase 2 task: separate lead-time calibration with disjoint
calibration residuals, minimum sample counts, explicit pooled fallback, and
coverage/width/interval-score diagnostics. Final and seasonal holdouts must
remain outside calibration.

## Claims boundary

This run verifies software execution and public historical regional
backtesting on the exact HEAD above. It does not establish site-level
forecast accuracy, facility deployment, dispatch feasibility, physical
resource coordination, energy-cost reduction, reliability improvement, or
customer savings. Synthetic fixtures remain software tests only; measured
site data must be separately identified and evaluated before making site
claims.
