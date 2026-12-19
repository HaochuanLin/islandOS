# Phase 2 OPSD evidence — 2026-12-05

## Run identity and verification

- Workflow: [OPSD public regional forecast backtest #97](https://github.com/HaochuanLin/islandOS/actions/runs/47477386748)
- Evaluated code HEAD: `7286805dbb0e0f3efe2c965ccfda506681af6f12`.
- Workflow result: success; the full Python suite and both regional backtests completed.
- Full Python suite: **1,737 passed, 4 skipped, 155 warnings, 589 subtests passed** (118.45 s).
- Source: Open Power System Data, Time series package 2020-10-06.
- Source CSV SHA-256 (both regions): `6a7f2bc571314cbf9c321cc03437691cd4be95c3a6f075e60ff99e8035c704c8`.
- Each selected region window contains 8,734 contiguous hourly observations and four signals: load, solar, wind, price.
- Evidence class: `public_historical`, country/control-area/bidding-zone aggregate; `site_telemetry=false`, `synthetic=false`, and no customer savings claim.

| Region | UTC window | Selected-history SHA-256 | Artifact ID | Artifact ZIP SHA-256 |
|---|---|---|---:|---|
| AT | [2015-03-29 04:00, 2016-03-27 02:00) | `56bfbc81fb97094a435cb0ba612f0fe70bcf1a369ef1a903977891f50432fcd5` | 15913794905 | `96ad67005ea3765262b0bbba8a5e3145421e22a29716535c07248ad6b51551` |
| DE_LU | [2019-03-31 04:00, 2020-03-29 02:00) | `ddbb3bf3c8679137c38afdcc1329708b911fced44787266ed5ca4da57931bfb3` | 15914810726 | `e806b10d066d3f7b3427453670dc311b822c2c2062534c9cb0240e1c551e9e42` |

Both ZIP files were downloaded from GitHub Actions and their SHA-256 digests recomputed locally; both match the artifact metadata. Each archive contains `report.json`, `window.json`, `source.sha256`, and `summary.md`.

## Canonical final 168-hour holdout

| Region | Signal | Selected model | MAE | RMSE | Bias (prediction − actual) | Empirical band coverage |
|---|---|---|---:|---:|---:|---:|
| AT | Load (kW) | Seasonal Naive | 916,982 | 1,079,270 | −736,006 | 88.69% (149/168) |
| AT | Solar (kW) | Seasonal Naive | 15,166.7 | 27,640.1 | −3,226.19 | 87.50% (147/168) |
| AT | Wind (kW) | Ridge autoregressive lag-only | 306,998 | 371,953 | −2,051.96 | 100.00% (168/168) |
| AT | Price (EUR/kWh) | Seasonal Naive | 0.00444643 | 0.00519673 | −0.000732143 | 100.00% (168/168) |
| DE_LU | Load (kW) | Seasonal Naive | 4,846,620 | 5,487,020 | −2,997,040 | 100.00% (168/168) |
| DE_LU | Solar (kW) | Seasonal Naive | 5,117,140 | 8,383,390 | −5,117,140 | 61.31% (103/168) |
| DE_LU | Wind (kW) | Recent Mean | 9,699,020 | 10,792,300 | 9,699,020 | 97.62% (164/168) |
| DE_LU | Price (EUR/kWh) | Ridge autoregressive lag-only | 0.0143779 | 0.0176828 | 0.0142551 | 94.64% (159/168) |

## Seasonal holdout findings

Each seasonal row is a 168-hour walk-forward test block. Selection uses only history preceding that block; the final chronological holdout is excluded. Earlier seasonal blocks can become history for later blocks.

| Region | Signal | Season | Selected model | MAE | RMSE | Bias | Coverage |
|---|---|---|---|---:|---:|---:|---:|
| AT | Wind | Summer 2015 | Recent Mean | 1,102,700 | 1,163,370 | 1,102,700 | 16.07% |
| AT | Wind | Spring 2015 | Ridge lag-only | 469,932 | 539,134 | 37,164.2 | 76.79% |
| AT | Price | Autumn 2015 | Seasonal Naive | 0.0148571 | 0.0192035 | 0.0139405 | 68.45% |
| AT | Solar | Winter 2016 | Seasonal Naive | 29,303.6 | 60,477.1 | 29,113.1 | 73.81% |
| DE_LU | Price | Winter 2020 | Seasonal Naive | 0.0264302 | 0.03008 | −0.0262746 | 42.26% |
| DE_LU | Wind | Winter 2020 | Recent Mean | 13,670,300 | 16,661,700 | 13,463,600 | 64.29% |
| DE_LU | Load | Summer 2019 | Seasonal Naive | 9,100,640 | 10,585,400 | −8,153,220 | 64.88% |
| DE_LU | Solar | Summer 2019 | Seasonal Naive | 1,011,570 | 1,886,110 | 995,083 | 96.43% |

The complete seasonal tables, including all signals and seasons, are preserved in the artifact summaries. Material regime sensitivity remains: AT wind coverage is 16.07% in summer 2015; DE_LU price coverage is 42.26% in winter 2020. The final holdout alone would conceal these weaknesses.

## Interpretation and limitations

- The immutable request-sequence guard and its regression tests passed in the same full Python run as both regional backtests.
- The reports preserve `public_historical` provenance. These are regional aggregates, not measured facility telemetry.
- Empirical band coverage is not a calibrated probability guarantee. Coverage remains highly signal- and season-dependent.
- Ridge is selected for only a subset of signal/windows; this does not establish stable Ridge dominance or justify promoting it to the application default.
- These two one-year regional windows are not independent site replications or broad climate-regime validation. They do not establish site accuracy, dispatch feasibility, reliability improvement, or customer savings.

## Remaining Phase 2 gates

1. Add further regions and multiple historical periods with documented signal definitions and coverage.
2. Investigate seasonal signed-bias drift and low-coverage regimes, especially wind and price.
3. Compare candidates on identical timestamps and report simple baselines alongside Ridge; do not promote a model based on isolated wins.
4. Keep forecast-to-planning provenance, units, UTC grid, and uncertainty semantics explicit. The physical optimizer adapter remains a separate, uncompleted integration task.
5. Do not infer customer economics from these forecast metrics; cost/reliability comparisons require a separately verified site or scenario dataset and physically defensible dispatch replay.


## Subsequent PR verification — 2026-12-06

The evidence above was generated by OPSD workflow #97 on code HEAD
`7286805dbb0e0f3efe2c965ccfda506681af6f12`. The documentation-only commit
`ad7b51807045898863d77a90092ab54d5462cf1a` was subsequently checked by the
PR-triggered workflows:

- All 7/7 PR workflows completed successfully.
- Python 3.11 full suite: **1,737 passed, 4 skipped, 155 warnings, 589 subtests passed**
  (137.05 seconds).
- Dependency audit, RO simulation, Windows gateway, container smoke, Page05
  responsive, and the existing Nan'ao regression all completed successfully.
- No push-triggered OPSD run was returned for the documentation-only HEAD.
  Therefore the two regional artifacts above remain evidence for code HEAD
  `7286805`, not a newly regenerated backtest on `ad7b518`.

This update verifies repository CI for the documentation commit; it does not
change the provenance or evaluation scope of the OPSD results.
