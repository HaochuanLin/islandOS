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

## Schema parity status

The original report's schema concern is superseded by the direct Run #98 artifact reinspection below. Both regional reports use the canonical schema.

## Interpretation and remaining limits

- The final holdout is one 168-hour block per region.
- Seasonal holdout and interval diagnostics are available in the DE_LU canonical report only; do not infer them for AT.
- Public historical aggregates do not establish measured-site forecast accuracy, dispatch feasibility, reliability improvement, or customer savings.
- Mixed model winners and material signed bias mean Ridge must remain an evaluated candidate, not a default-model promotion.
- Phase 2 remains open pending schema parity, repeated seasonal/lead-time evidence for both regions, and a typed, tested forecast-to-optimizer boundary.


## Correction after direct artifact reinspection — 2026-12-12

The two ZIPs listed above were re-downloaded from OPSD workflow #98 and their SHA-256 digests were recomputed from the downloaded bytes. The earlier "Important schema inconsistency" section above is **incorrect**: it described an earlier inspection error, not the contents of these artifacts. Both Run #98 reports use the same canonical top-level schema and both contain the canonical PredictionEngine evaluation, four seasonal holdouts, and per-signal interval diagnostics. This correction supersedes that section.

### Exact artifact verification

- Workflow: [OPSD public regional forecast backtest #98](https://github.com/HaochuanLin/islandOS/actions/runs/48469199605)
- Evaluated HEAD: `fec63921d98354f519270c9cb675d735a7b86cb6`
- Full Python suite, AT and DE_LU jobs: all completed successfully.
- AT artifact ID `16364173601`, 506,770 bytes, SHA-256 `b4cb834015ecc6c918c688ba335bc72f2070b5737c64345253a21d99f036fd58`.
- DE_LU artifact ID `16364489178`, 537,884 bytes, SHA-256 `91c1207e23d18dc7babeb300ec66a250d330887a3f2d9a93baf9823f0f11a07c`.
- The independently computed ZIP hashes match the GitHub artifact digests.
- Both reports contain `canonical_prediction_service`, `rolling_validation`, `signals`, `data_provenance`, and `evaluation_scope`; each has four seasonal holdout windows.
- Both selected histories contain 8,734 hourly observations and are labelled public historical regional aggregates, not site telemetry.

### Final 168-hour holdout

| Region | Signal | Selected model | MAE | RMSE | Bias (prediction − actual) |
|---|---|---|---:|---:|---:|
| AT | Load | Seasonal Naive | 817.79 MW | 1,098.64 MW | +758.84 MW |
| AT | Solar | Seasonal Naive | 40.46 MW | 82.01 MW | −39.32 MW |
| AT | Wind | Persistence | 488.10 MW | 639.31 MW | −264.20 MW |
| AT | Price | Ridge autoregressive | 8.67 EUR/MWh | 10.78 EUR/MWh | +6.01 EUR/MWh |
| DE_LU | Load | Ridge autoregressive | 5,602.17 MW | 6,780.80 MW | −4,035.09 MW |
| DE_LU | Solar | Seasonal Naive | 1,815.38 MW | 3,999.63 MW | −742.70 MW |
| DE_LU | Wind | Persistence | 10,869.35 MW | 13,057.29 MW | −5,472.31 MW |
| DE_LU | Price | Seasonal Naive | 12.25 EUR/MWh | 16.44 EUR/MWh | +5.61 EUR/MWh |

These are final-holdout errors on geographically aggregated OPSD histories. Raw MAE is not comparable across signals or regions without accounting for unit and scale.

### Empirical interval coverage

Nominal level is 90%; coverage is descriptive on the untouched final holdout, not a probabilistic guarantee.

| Signal | AT final coverage | DE_LU final coverage |
|---|---:|---:|
| Load | 88.69% | 100.00% |
| Solar | 87.50% | 61.31% |
| Wind | 100.00% | 97.62% |
| Price | 100.00% | 94.64% |

Seasonal holdouts also reveal substantial regime dependence:

- AT wind summer 2015: 16.07%; AT price autumn 2015: 68.45%.
- DE_LU price winter 2020: 42.26%; DE_LU load summer 2019: 64.88%.

The low solar and seasonal price/wind coverage should remain explicit blockers for operational use. Wider bands alone are not a solution unless their width and resulting decision costs are evaluated.

### Current interpretation

The report-schema parity issue is resolved for Run #98; it must not remain listed as an open blocker. The remaining evidence gaps are substantive: only one final 168-hour chronological holdout per region, limited annual source windows, substantial seasonal under-coverage, and no measured-site validation. Ridge wins only selected signal/region combinations and is not consistently dominant. Keep it opt-in.

No customer-site accuracy, dispatch feasibility, reliability improvement, deployment, or customer savings are established. Phase 2 remains open pending repeated independent chronological windows, stronger seasonal/lead-time evaluation, and a typed, tested forecast-to-optimizer boundary.
