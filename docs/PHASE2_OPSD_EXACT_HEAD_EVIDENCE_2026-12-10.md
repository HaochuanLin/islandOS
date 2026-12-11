# OPSD exact-head evidence — 2026-12-10 run

## Provenance

- Repository: `HaochuanLin/islandOS`
- Branch: `feat/phase2-ridge-canonical-candidate`
- Evaluated commit: `fec63921d98354f519270c9cb675d735a7b86cb6`
- Workflow: [OPSD public regional forecast backtest #98](https://github.com/HaochuanLin/islandOS/actions/runs/48469199605)
- Workflow conclusion: success; all three jobs completed successfully (full Python suite, AT, DE_LU).
- Source package version: OPSD 2020-10-06
- Source CSV SHA-256 (both regions): `6a7f2bc571314cbf9c321cc03437691cd4be95c3a6f075e60ff99e8035c704c8`
- Site telemetry: false
- Customer savings claimed: false

## Reproducible artifacts

| Region | Artifact ID | ZIP SHA-256 (GitHub digest and downloaded bytes) | Selected observations | UTC window |
|---|---:|---|---:|---|
| AT | 16364173601 | `b4cb834015ecc6c918c688ba335bc72f2070b5737c64345253a21d99f036fd58` | 8,734 | 2015-03-29 04:00 to 2016-03-27 02:00 |
| DE_LU | 16364489178 | `91c1207e23d18dc7babeb300ec66a250d330887a3f2d9a93baf9823f0f11a07c` | 8,734 | 2019-03-31 04:00 to 2020-03-29 02:00 |

Each ZIP contains `report.json`, `window.json`, `source.sha256`, and `summary.md`. Both downloaded ZIP byte streams were independently hashed and matched the GitHub artifact digest.

## Final 168-hour holdout — reported values

These are country/control-area aggregates, not site measurements. Units are preserved as reported; do not compare raw errors across signals or regions without unit and scale normalization.

### AT (legacy report schema; MW, EUR/MWh)

| Signal | Selected model | MAE | RMSE | Bias (prediction − actual) |
|---|---|---:|---:|---:|
| Load | seasonal_naive_24h | 817.792 MW | 1,098.636 MW | +758.839 MW |
| Solar | seasonal_naive_24h | 40.457 MW | 82.015 MW | −39.319 MW |
| Wind | persistence | 488.098 MW | 639.308 MW | −264.200 MW |
| Price | ridge_autoregressive | 8.666 EUR/MWh | 10.785 EUR/MWh | +6.008 EUR/MWh |

### DE_LU (canonical report schema; MW, EUR/MWh)

| Signal | Selected model | MAE | RMSE | Bias (prediction − actual) | Empirical band coverage |
|---|---|---:|---:|---:|---:|
| Load | ridge_autoregressive | 5,602.174 MW | 6,780.800 MW | −4,035.090 MW | 100.00% |
| Solar | seasonal_naive_24h | 1,815.378 MW | 3,999.626 MW | −742.697 MW | 61.31% |
| Wind | persistence | 10,869.354 MW | 13,057.291 MW | −5,472.309 MW | 97.62% |
| Price | seasonal_naive_24h | 12.251 EUR/MWh | 16.441 EUR/MWh | +5.610 EUR/MWh | 94.64% |

Coverage above is reported for the untouched final holdout only. It is descriptive empirical-band coverage, not a probabilistic guarantee.

## Important schema inconsistency — Phase 2 blocker

The two successful regional jobs did **not** emit the same report schema:

- AT `report.json` exposes the older shape: top-level signal fields such as `holdout_mae`, `holdout_rmse`, `holdout_bias`, `baseline_metrics`, and `residual_abs_error_p90`. It has no canonical rolling-fold / seasonal-holdout diagnostic structure.
- DE_LU `report.json` exposes the canonical shape: `canonical_prediction_service`, `rolling_validation`, per-signal `holdout_metrics`, `holdout_interval_diagnostics`, disjoint selection/calibration fold indices, and seasonal holdouts.

Consequently, the green workflow proves both regional jobs exited successfully, but does **not** prove equivalent canonical evaluation was performed for AT and DE_LU. In particular, AT cannot be used as evidence for the documented disjoint calibration, seasonal holdout, or lead-time diagnostics.

This discrepancy should be resolved before treating the two-region Phase 2 quality gate as met. Inspect the regional CLI/workflow arguments and ensure both regions call the same canonical evaluator and serialize the same versioned report schema. Add a test asserting required top-level keys and required per-signal fields for both region configurations. If the legacy AT path is intentional, label it explicitly in the workflow and summary rather than presenting it as equivalent to the canonical evaluation.

## Interpretation and remaining limits

- The final holdout is one 168-hour block per region.
- Seasonal holdout and interval diagnostics are available in the DE_LU canonical report only; do not infer them for AT.
- Public historical aggregates do not establish measured-site forecast accuracy, dispatch feasibility, reliability improvement, or customer savings.
- Mixed model winners and material signed bias mean Ridge must remain an evaluated candidate, not a default-model promotion.
- Phase 2 remains open pending schema parity, repeated seasonal/lead-time evidence for both regions, and a typed, tested forecast-to-optimizer boundary.
