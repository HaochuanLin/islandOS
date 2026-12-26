# OPSD exact-head evidence — 2026-12-24

## Scope and code revision

This report records the push-triggered OPSD run for exact feature-branch code revision
`e6c53bb80985fa0f23d85eebe8e10f1c9dec7ade` on
`feat/phase2-ridge-canonical-candidate`.

- Workflow: [OPSD public regional forecast backtest #51506487199](https://github.com/HaochuanLin/islandOS/actions/runs/51506487199)
- Full Python suite: 1,737 passed, 4 skipped, 155 warnings, 589 subtests passed (Python 3.11.18; 150.70 s).
- Regional jobs: AT and DE_LU both succeeded, including official OPSD CSV download, contiguous-window selection, rolling-origin evaluation, report validation, and artifact upload.
- Evidence class: public historical regional aggregate; not site telemetry.
- Synthetic: false. Customer savings claimed: false.

## Artifacts and source provenance

The two artifacts were downloaded from GitHub Actions and their JSON/Markdown contents inspected.

| Region | Artifact ID | Size (bytes) | Uploaded ZIP SHA-256 |
|---|---:|---:|---|
| AT | 17736286042 | 506,770 | `2bc41bdb14bf8a2d87ccdc75dc27615bd5236fd7e0f0a5a7cd35469771263783` |
| DE_LU | 17736127161 | 537,884 | `d533e6ba79e571181924de94ada0b079962ee79e431b0fb68d088f038d5de0b8` |

Both reports identify the same downloaded source CSV SHA-256:
`6a7f2bc571314cbf9c321cc03437691cd4be95c3a6f075e60ff99e8035c704c8`.

| Region | Selected observations | Selected UTC window | Selected-history SHA-256 |
|---|---:|---|---|
| AT | 8,734 | 2015-03-29 04:00 to 2016-03-27 02:00 (exclusive) | `56bfbc81fb97094a435cb0ba612f0fe70bcf1a369ef1a903977891f50432fcd5` |
| DE_LU | 8,734 | 2019-03-31 04:00 to 2020-03-29 02:00 (exclusive) | `ddbb3bf3c8679137c38afdcc1329708b911fced44787266ed5ca4da57931bfb3` |

The selected windows are separate one-year historical series, not simultaneous site measurements.

## Final chronological 168-hour holdout

Metrics are in each signal's native unit. Bias is prediction minus actual.

| Region | Signal | Selected candidate | MAE | RMSE | Bias | Existing pooled-band coverage |
|---|---|---|---:|---:|---:|---:|
| AT | Load (kW) | Seasonal naive | 916,982 | 1,079,270 | -736,006 | 88.69% (149/168) |
| AT | Solar (kW) | Seasonal naive | 15,166.7 | 27,640.1 | -3,226.19 | 87.50% (147/168) |
| AT | Wind (kW) | Ridge lag-only | 306,998 | 371,953 | -2,051.96 | 100.00% (168/168) |
| AT | Price (EUR/kWh) | Seasonal naive | 0.00444643 | 0.00519673 | -0.000732143 | 100.00% (168/168) |
| DE_LU | Load (kW) | Seasonal naive | 4,846,620 | 5,487,020 | -2,997,040 | 100.00% (168/168) |
| DE_LU | Solar (kW) | Seasonal naive | 5,117,140 | 8,383,390 | -5,117,140 | 61.31% (103/168) |
| DE_LU | Wind (kW) | Recent mean | 9,699,020 | 10,792,300 | 9,699,020 | 97.62% (164/168) |
| DE_LU | Price (EUR/kWh) | Ridge lag-only | 0.0143779 | 0.0176828 | 0.0142551 | 94.64% (159/168) |

## Seasonal holdout findings

The existing bounds remain a single pooled empirical radius per signal and run. Lead-time buckets in the reports are diagnostic slices, not separate horizon-specific bounds.

Selected seasonal coverage failures include:

| Region | Season | Signal | Coverage |
|---|---|---|---:|
| AT | Summer 2015 | Wind | 16.07% |
| AT | Autumn 2015 | Price | 68.45% |
| DE_LU | Summer 2019 | Load | 64.88% |
| DE_LU | Winter 2020 | Price | 42.26% |
| DE_LU | Winter 2020 | Wind | 64.29% |

These failures reinforce that the empirical bands are not calibrated probability intervals. Ridge is not a universally superior model; simpler baselines win most final-holdout signal comparisons.

## Separate PR checks and security blocker

For the same code revision, the PR-triggered workflow records show:

- Python unit tests: success.
- RO simulation: success.
- Windows telemetry gateway: success.
- Container web smoke: success.
- Page05 responsive layout: success.
- Existing Nan'ao regression: success (regression-only; no Nan'ao product work).
- Python dependency audit: failure.

The audit failure is tracked separately from the successful OPSD run. It affects
`requirements-ci.lock` and `requirements-runtime.lock`, both pinning
`pillow==13.0.0`, due to
[CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9).
As of this report, the advisory lists no patched release. No dependency upgrade,
security-ignore, or claim of remediation is made here.

## Interpretation and next Phase 2 gate

This run proves that the current code revision completed reproducible rolling-origin evaluation on two OPSD regional historical datasets. It does not establish measured-site accuracy, dispatch feasibility, deployment readiness, or customer savings.

Next:
1. Resolve the dependency audit transparently. If a temporary narrow ignore is considered before a fixed Pillow release exists, CI must fail automatically when a fix is published, the advisory is withdrawn, or the pin changes; remove the ignore together with the verified upgrade.
2. Implement lead-time-specific empirical radii (1–24, 25–72, 73–168 hours) using only reserved calibration folds, with minimum sample counts and an explicit pooled fallback.
3. Preserve disjoint model-selection and calibration folds; never use final or seasonal holdout actuals to construct intervals.
4. Compare pooled versus lead-time-specific methods by coverage, mean width, and Winkler-style score for each signal, season, and lead bucket.
5. Keep the forecast-to-optimizer boundary typed and provenance-aware; do not imply that `PlanningForecast` is already accepted by the physical optimizer.
