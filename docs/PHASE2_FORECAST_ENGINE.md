# Phase 2 — Multi-signal forecast engine

## Objective

Provide a reusable, auditable forecasting service for aligned hourly energy and resource signals. The engine is designed to forecast signals such as PV output, wind output, essential load, flexible demand, water demand, and electricity price. Each signal declares its unit and whether negative values are physically permitted.

This phase is a forecasting capability, not an end-to-end customer deployment. The current implementation is an experimental prototype and does not claim site-calibrated accuracy.

## Public historical data input

A strict local-file adapter for the Open Power System Data (OPSD) hourly package is available in [`docs/PHASE2_PUBLIC_DATA.md`](PHASE2_PUBLIC_DATA.md). It maps selected region columns for load, solar, wind, and day-ahead price into the engine's aligned UTC data contract, preserving source-column provenance and a SHA-256 digest. The OPSD package is historical (2015 to mid-2020), geographically aggregated, and is intended for reproducible engineering backtests—not live market forecasts or site-level claims. Water demand is not present in this source.

## Current implementation

`islandos_core/forecast_engine.py` exposes `forecast_signals(...)` and returns a `ForecastBundle` containing:

- Forecasts for every supplied signal, each with its own selected model and unit.
- Exact UTC target timestamps and point predictions.
- Lower and upper planning bounds based on the 90th percentile of absolute chronological holdout errors.
- A chronological holdout score (MAE, RMSE, signed bias) and separate baseline scores.
- A SHA-256 digest of the normalized timestamps, units, and input values.

### Candidate models

1. **Persistence:** repeat the latest observed value.
2. **24-hour seasonal naive:** repeat the most recent daily profile.
3. **Ridge autoregression:** a small regularized regression model using lagged values (1, 2, 3, 24, and 48 hours) and hour/day-of-week cyclical features.

The model is selected independently for each signal. Ridge is used only when its recursive chronological holdout MAE is strictly lower than the strongest baseline. Otherwise the strongest baseline remains selected. This prevents a more complicated model from being chosen merely because it is labelled AI. After selection, the ridge model is refit on the full history available at forecast time; holdout observations are never used to score the candidate before selection.

The holdout is the final contiguous 20% of the supplied history. The model is trained only on the earlier portion. Multi-step forecasts are evaluated recursively: predictions, not future actual observations, are fed back into later steps.

## Data contract

- At least 72 hourly observations per signal.
- Timestamps must be timezone-aware, strictly ordered, and contiguous at one-hour intervals. They are normalized to UTC.
- Each signal must have exactly one value per timestamp and an explicit non-empty unit.
- Values must be numeric and finite. Negative values are allowed unless the signal is declared non-negative.
- Forecast horizon is 1–168 hours.
- No missing-value imputation, clipping of source observations, or silent unit conversion is performed.
- Non-negative forecasts are clipped at zero; negative-price signals must be explicitly allowed by omitting them from `non_negative_signals`.

## Legacy forecast-to-planning compatibility contract

The example below documents the `ForecastBundle` compatibility path in
`islandos_core/forecast_contract.py`. It is not the return type of the
canonical site-signal catalog described later in this document.

For new site-forecast work, use one of these canonical entry points:

- `forecast_site_signals(...)` returns a `SiteForecastBundle`; its
  `planning` field is a validated `PlanningForecast`.
- `CanonicalForecastRuntime.prepare(...)` accepts a typed
  `ForecastBundleRequest` and returns the same `PlanningForecast` contract.

The canonical contract is implemented by
`islandos_core/canonical_runtime.py`. It carries:

- One shared, UTC-normalised target timestamp grid.
- Read-only point-value, lower-bound, and upper-bound mappings.
- Explicit units and selected model IDs for each required signal.
- A bundle digest and per-signal input-history digests.
- An explicit per-signal data provenance class.
- Per-signal validation metrics and the exact rolling folds used for model selection.
- Interval method, nominal level, calibration sample count, and whether calibration folds are disjoint from selection.
- Limitations inherited from the forecast service.

The adapter rejects missing required signals, unit mismatches, unequal
horizons, misaligned or non-hourly timestamps, malformed provenance digests,
non-finite values, and bounds that do not contain the point forecast. The
caller supplies the exact signal allow-list and expected units; extra signals
are not silently promoted into a planning request.

Each forecast also carries one explicit data provenance class: `synthetic_demo`,
`public_historical`, `measured_site`, or `unspecified`. The default is
`unspecified`; the engine never infers measured-site status from an upload,
filename, or realistic-looking values. The OPSD evaluator explicitly marks its
regional history `public_historical`, and the synthetic optimizer demo explicitly
marks its fixtures `synthetic_demo`. `PlanningForecast` preserves this class per
signal alongside the history digest, so a later optimizer adapter can retain the
evidence boundary without guessing.

`islandos_core/forecast_optimizer_adapter.py` currently consumes the older
`ForecastBundle` type. It does not yet accept `PlanningForecast`, and there
is no automatic conversion between these two paths. Do not cast one contract
to the other or manually copy arrays around this boundary. A later integration
phase must add a typed adapter and test exact timestamp alignment, unit
semantics, required-signal selection, provenance preservation, physical
constraints, and service-equivalent economic comparisons. This document does
not claim that the canonical prediction engine is already connected to the
physical optimizer.

## Legacy ForecastBundle adapter example

A validated, policy-free hand-off is available in `islandos_core/forecast_contract.py`:

```python
from islandos_core.forecast_contract import build_forecast_planning_input

planning_input = build_forecast_planning_input(
    forecast_bundle,
    {"pv": "kW", "critical_load": "kW", "tariff": "USD/kWh"},
)
```

The caller supplies the exact signal allow-list and expected units. The adapter rejects missing signals, unit mismatches, non-finite values, invalid prediction bounds, malformed history digests, and signals whose forecast timestamps do not align exactly. Equivalent timezone-aware timestamps are normalized to UTC before comparison and hand-off. Returned signal mappings are read-only so a downstream component cannot accidentally mutate the forecast snapshot. It returns common target timestamps, point forecasts, lower/upper planning bounds, units, selected model IDs, and the source-history SHA-256 digest. Extra signals are ignored unless explicitly requested.

This is a data contract only: it does not choose equipment schedules, optimize costs, assume asset constraints, or issue commands. A downstream optimizer must still apply physical limits, operating constraints, tariff semantics, and reliability requirements explicitly.

## Uncertainty and interpretation

The displayed bounds are descriptive empirical planning bands, not calibrated probability intervals. By default, `PredictionEngine` uses all sampled rolling-origin folds for candidate selection and reuses those same residuals for the band (`shared_selection`). This preserves the established application forecast-selection behavior; adding a Phase 2 calibration experiment must not silently change customer-facing schedules or their economic baselines. For independent evaluation, construct `PredictionEngine(separate_interval_calibration=True)`. When at least four complete folds are available, that mode reserves the later 20% of deterministically sampled folds (at least two) for interval residuals and uses only the earlier folds for candidate selection. The selected model is replayed on those later calibration folds with fold-local expanding histories. With fewer than four sampled folds, it falls back to `shared_selection`. The exact selection and calibration fold indices are carried into the forecast result, bundle digest, and PlanningForecast quality evidence. The OPSD public-history evaluator explicitly opts into disjoint calibration; the default application and optimizer path does not. Disjoint residuals avoid directly ranking candidates with the calibration folds, but they are not split conformal calibration: rolling windows are serially dependent, the data may be non-stationary, and no probabilistic coverage guarantee is claimed. The OPSD evaluator now reports `holdout_interval_diagnostics` against the untouched final chronological holdout and each seasonal holdout. It records observed coverage, the gap from the nominal level, lower/upper misses, mean width, a Winkler-style mean interval score, and lead-time buckets (1–24, 25–72, and 73+ hours where present). The interval score adds a penalty of `2 / (1 - nominal_coverage)` times the distance of an observation outside either bound to the interval width. It therefore exposes the width-versus-miss trade-off; compare it only within the same signal and unit, not across different signals. It remains a descriptive score for the existing empirical bands, not a probability-calibration guarantee. Holdout actuals are used only after the forecast and bounds are fixed. These measurements are independent holdout diagnostics, not proof that the band is calibrated or probabilistic. Forecast errors may grow with horizon; inspect the lead-time buckets rather than assuming a constant-width band is adequate.

A model winning on one supplied history is not proof of future skill. Evaluation must use representative data, compare against baselines, inspect seasonal and stress periods, and repeat across multiple chronological windows. Synthetic data validates software behavior only.

## Deliberate exclusions

- No external weather, market, outage, or calendar covariates yet.
- No deep learning or large pretrained time-series model.
- No automatic model deployment or continuous online learning.
- No canonical `PlanningForecast`-to-optimizer adapter or forecast-driven closed loop in this phase; the planner contract is defined, but the current physical optimizer adapter still consumes the legacy `ForecastBundle` path.
- No live telemetry ingestion, equipment command, or autonomous control.
- No claim of measured customer savings or site accuracy.

## Next engineering gates

1. Complete and inspect the AT / DE_LU OPSD reports with repeated meteorological-season holdouts; verify source digests, training-prefix digests, common candidate accounting, and non-overlap with the final holdout.
2. Re-run and inspect AT / DE_LU reports using the disjoint rolling calibration split; compare seasonal and lead-time coverage, interval width, and directional misses. If under-coverage remains, evaluate a lead-specific or regime-aware calibration method on separate data. Do not promote empirical holdout coverage into a probabilistic guarantee.
3. Review MAE, RMSE, signed bias, and candidate stability by signal, season, and horizon before considering any model-promotion policy. Do not use one annual aggregate score as a substitute for seasonal evidence.
4. Add exogenous covariates only where timestamp alignment and availability-at-decision-time are proven.
5. In the subsequent integration phase, add a typed adapter from `PlanningForecast` to the physical evaluator, then compare forecast-driven decisions against a transparent baseline without weakening service constraints.
6. Promote a model only when it consistently beats transparent baselines on relevant held-out data and stress cases.


## Canonical site signal catalog

The semantic signal vocabulary is maintained in `islandos_core/forecast_signal_catalog.py`.
Use `forecast_site_signals(...)` when forecasting site data so known signals share
one domain, unit, and physical-sign contract across data onboarding and prediction.
This is the canonical new-work entry point: it routes each signal through the
pluggable `PredictionEngine` in `islandos_core/prediction_engine.py`, not a new
parallel model registry.

The catalog currently covers:
- Energy supply: PV, wind, grid import/export, and diesel generation.
- Energy demand: total site load and flexible load.
- Storage: battery charge, discharge, and state of charge.
- Prices: electricity tariff (including explicitly currency-labelled negative prices).
- Resource/fuel demand: hourly water demand and diesel fuel consumption.
- Environment: ambient temperature.

Example:

```python
from islandos_core.forecast_signal_catalog import forecast_site_signals

bundle = forecast_site_signals(
    timestamps,
    {
        "pv_power_kw": pv_kw,
        "load_kw": load_kw,
        "tariff_per_kwh": tariff,
        "water_demand_m3_per_hour": water_demand,
    },
    {
        "pv_power_kw": "kW",
        "load_kw": "kW",
        "tariff_per_kwh": "USD/kWh",
        "water_demand_m3_per_hour": "m3/h",
    },
    horizon=24,
)
```

Known signal IDs enforce their canonical unit and non-negative/negative-value
semantics before entering the common model-selection pipeline. Custom signals
remain supported when callers provide explicit units; their physical sign
semantics are not guessed. The catalog is a semantic validation layer, not a
claim that every signal has site-trained or externally validated model skill.


### Model evaluation and replacement

`forecast_site_signals` accepts an optional `PredictionEngine`. The default
By default the engine registers persistence, 24-hour seasonal-naive, recent-mean,
and linear-trend candidates. A separate univariate Ridge candidate can be
registered explicitly for controlled evaluation; it is not enabled in the
application default path until its comparative evidence is reviewed. The engine
ranks the candidates that were explicitly registered using rolling-origin replay. A customer or integrator can
supply a separately configured engine with one or more registered candidates;
the selected model ID/version and input-history digest remain in each result.

For a requested forecast horizon, model selection must use the same validation
horizon rather than silently ranking a 168-hour forecast with 24-hour errors.
The OPSD report therefore sets `backtest_horizon` to the requested forecast
horizon. When rolling validation is enabled, the same fold cap is passed to
selection and to the per-horizon diagnostics; the report records the horizon,
cap, and original fold indices. If the selection horizon is included in
`rolling_horizons`, the selection folds are a subset of the full diagnostic
folds. In `disjoint_rolling_folds` mode, selection and interval-calibration
indices must be disjoint and their union must equal the full diagnostic fold
set. Selection metrics are recomputed only from selection folds: MAE and bias
are sample-weighted means, while RMSE is the square root of the
sample-weighted mean squared fold RMSE. They must not be compared with the
aggregate metric over all diagnostic folds, because that aggregate also
contains the reserved calibration folds. In `shared_selection` mode, selection
and calibration both use the full diagnostic fold set. This keeps model
selection, residual-based bands, and the reported comparison on one auditable
evaluation scope without conflating the two fold populations.

```python
from islandos_core.forecast_signal_catalog import forecast_site_signals
from islandos_core.prediction_engine import PredictionEngine

engine = PredictionEngine(include_builtin_candidates=False)
engine.register(MyForecastCandidate())  # implements model_id, version, predict(...)
bundle = forecast_site_signals(timestamps, history, units, horizon=24, engine=engine)
selected = bundle.results["pv_power_kw"].model_id
```

The optional canonical `PredictionEngine` candidate is registered as
`ridge_autoregressive_lag_only` and is intentionally distinct from the
`ridge_autoregressive` timestamp-aware implementation in the older
`forecast_engine.py` path. It is enabled explicitly in the OPSD evaluation CLI,
not in the default application engine. It uses lag features 1, 2, 3 and the configured
`season_length`, standardises features using only the current training history,
and fits an L2-regularised least-squares model. Each rolling fold refits from
that fold's training prefix, then forecasts recursively. The selected candidate
is refit on the full pre-holdout history for the final forecast. The model does
not use calendar, weather, market, or other signal covariates; it is univariate.
Its alpha value is included in the registered model version. Insufficient
history or an invalid/non-finite output makes the candidate ineligible rather
than silently repairing its forecast. The legacy and canonical Ridge scores
must remain separate because their feature sets and evaluation paths differ.

For audit reports, `PredictionEngine.evaluate_candidates_detailed(...)`
returns both the ranked eligible candidates and an explicit reason for every
registered candidate excluded by the signal or output contract.
The existing `evaluate_candidates(...)` method remains a compatibility wrapper
that returns only the ranked metrics tuple. Public-data reports use the detailed
form so a candidate cannot disappear from a rolling comparison without an
explanation.

Candidate registration is a software extension point, not automatic model
promotion to production. Candidate suitability still depends on representative
chronological backtests, data quality, and site-specific review.

## Verification protocol — 2026-12-10 rerun

The current PR head has passed its PR-triggered checks, but its most recent inspected AT / DE_LU public-data artifacts predate the current head. A documentation-only push to this file is intentionally used to rerun the path-filtered OPSD workflow against the exact current branch revision; it does not change forecasting code or upgrade the evidence status by itself.

When inspecting that run, keep the following populations separate:

- **Candidate selection folds:** only these folds may determine the selected model and selection metrics.
- **Interval-calibration folds:** in `disjoint_rolling_folds` mode these must be disjoint from selection folds; they are used to form descriptive empirical bands, not to rank candidates.
- **Final chronological holdout:** this remains untouched until the forecast and bounds are fixed.
- **Seasonal holdouts:** each must use only pre-window history for selection and must not overlap the final chronological holdout.

For each region and signal, inspect MAE, RMSE, signed bias, WAPE where defined, lower/upper miss counts, observed coverage, mean interval width, Winkler-style interval score, and the 1–24 / 25–72 / 73+ hour buckets. Record sample counts and exact UTC boundaries beside every metric. Do not compare raw errors across different units or scales; compare candidate metrics only on identical timestamps and horizons. A lower interval score is meaningful only for the same signal, unit, nominal level, and evaluation population.

Do not promote a candidate based on one region, one season, or the final 168-hour window. A promotion decision requires repeated improvement over transparent baselines across relevant seasonal and lead-time holdouts, with signed-error behavior and interval misses reviewed explicitly. If evidence is mixed, retain the simpler baseline and document the uncertainty. OPSD country/control-area aggregates remain public historical evidence, not measured-site validation, and none of these metrics establish customer savings or dispatch feasibility.

## Lead-time interval limitation and next validation gate

The current forecast output uses **one scalar absolute-error radius per signal and forecast run**. In disjoint-calibration mode, absolute residuals from all reserved calibration-fold positions are pooled to estimate that radius, and the same radius is applied to every target timestamp in the requested horizon. The OPSD report's 1–24, 25–72, and 73+ hour buckets are diagnostic slices of the resulting errors; they do **not** mean the emitted forecast bounds are lead-time-specific.

This distinction matters operationally: a wide pooled band can overstate uncertainty at short lead times while still under-covering longer leads, or conceal a seasonal/regime failure behind an acceptable aggregate. The observed seasonal under-coverage in the public regional reports is not repaired by merely reporting lead-time buckets.

A lead-time-aware interval experiment should remain a separate Phase 2 evaluation change and must:

1. Estimate bucket-specific radii using calibration folds only, never final or seasonal holdout actuals.
2. Define minimum calibration sample counts per bucket and an explicit, reported fallback when a bucket is too sparse (for example, the pooled calibration radius).
3. Record the radius, sample count, and fallback status per lead-time bucket in the report and forecast quality metadata.
4. Keep model-selection folds, interval-calibration folds, and untouched evaluation windows disjoint under the existing protocol.
5. Compare coverage, mean width, and Winkler-style score by signal, season, and lead-time bucket against the current pooled-radius method.

Until that experiment is implemented and evaluated, describe emitted bounds as pooled empirical planning bands, not lead-time-calibrated intervals. Do not use the diagnostic buckets as evidence that the current bounds adapt to forecast horizon.


## Verification update — 2026-12-14 exact PR head

The branch head before this documentation update was
`6f523bd226f0d41faa9f5fe8344459ca37165070`. Its PR-triggered GitHub Actions
checks completed **7/7 successfully**:

- Python unit tests: **1,737 passed, 4 skipped, 155 warnings, 589 subtests
  passed** in 113.45 seconds.
- Dependency audit, RO simulation, Windows telemetry gateway, container web
  smoke, Page05 responsive layout, and the existing Nan'ao regression check:
  all successful. Nan'ao remains regression-only.

The branch is **132 commits ahead / 2 behind** `main` at
`69750ef89531aa9ae3e61e41e9320b0813313616`. The two main-only commits are
the README restructuring; the current PR comparison reports no overlapping
README file in the feature diff. The PR remains Draft and unmerged.

The latest inspected OPSD artifacts are **not** from this PR head. Run
`49067768661` evaluated code HEAD
`74e81d39f87d7afbfd8a8f0470d39b8ef067435e`; its AT and DE_LU jobs succeeded
and its artifacts were independently downloaded and SHA-256 checked. No
push-triggered OPSD run was returned for `6f523bd`, so its regional backtest
must be rerun before the exact-head public-data evidence gate can be considered
current. The new documentation commit is intended to trigger the path-filtered
OPSD workflow again; its result and artifacts must be inspected separately.

No lead-time-specific interval calibration is implemented yet. The emitted
bands remain pooled empirical planning bands. The 1–24 / 25–72 / 73+ hour
buckets are diagnostics only. No probabilistic coverage guarantee, measured-site
accuracy, dispatch feasibility, or customer savings is claimed.

## Verification update — 2026-12-18 exact branch head

The branch head evaluated by the push-triggered OPSD workflow is
`60836ccbe996b335f46fe6233489e1eef1a5b3d8`. The workflow
[#50225897892](https://github.com/HaochuanLin/islandOS/actions/runs/50225897892)
completed successfully: the full Python suite and both regional jobs (AT and
DE_LU) passed.

- Full Python suite: **1,737 passed, 4 skipped, 155 warnings, 589 subtests
  passed** in 137.94 seconds (Python 3.11).
- AT and DE_LU both completed the official OPSD CSV download, contiguous
  four-signal window selection, rolling-origin evaluation, report validation,
  and artifact upload.
- AT artifact ID: `17196415001`, 506,770 bytes; GitHub upload digest
  `sha256:a8cfc5517cfbe548affa4b9286d8f89e7b3df8c756a13b0551d7e2664ea98780`.
- DE_LU artifact ID: `17196370502`, 537,696 bytes; GitHub upload digest
  `sha256:0441d45b561f9b05e62afe6179bec6c0c655d33953ae559e63911830dca742e6`.

Final 168-hour holdout results from this exact run:

| Region | Signal | Selected model | MAE | RMSE | Bias (prediction − actual) | Pooled-band coverage |
|---|---|---|---:|---:|---:|---:|
| AT | Load | Seasonal Naive | 916,982 kW | 1,079,270 kW | −736,006 kW | 88.69% |
| AT | Solar | Seasonal Naive | 15,166.7 kW | 27,640.1 kW | −3,226.19 kW | 87.50% |
| AT | Wind | Ridge lag-only | 306,998 kW | 371,953 kW | −2,051.96 kW | 100.00% |
| AT | Price | Seasonal Naive | 0.00444643 EUR/kWh | 0.00519673 EUR/kWh | −0.000732143 EUR/kWh | 100.00% |
| DE_LU | Load | Seasonal Naive | 4,846,620 kW | 5,487,020 kW | −2,997,040 kW | 100.00% |
| DE_LU | Solar | Seasonal Naive | 5,117,140 kW | 8,383,390 kW | −5,117,140 kW | 61.31% |
| DE_LU | Wind | Recent Mean | 9,699,020 kW | 10,792,300 kW | 9,699,020 kW | 97.62% |
| DE_LU | Price | Ridge lag-only | 0.0143779 EUR/kWh | 0.0176828 EUR/kWh | 0.0142551 EUR/kWh | 94.64% |

Seasonal diagnostics still show material under-coverage: AT wind summer 2015
16.07%, AT price autumn 2015 68.45%, DE_LU load summer 2019 64.88%, and DE_LU
price winter 2020 42.26%. These are empirical pooled-band diagnostics on
public regional aggregates. They are not measured-site performance, calibrated
probability guarantees, dispatch feasibility, or customer savings.

The PR-triggered checks for this same commit also completed **7/7 successfully**:
Python unit tests, dependency audit, RO simulation, Windows telemetry gateway,
container web smoke, Page05 responsive layout, and the existing Nan'ao
regression check. Nan'ao remains regression-only.

The feature branch remains Draft. No lead-time-specific interval calibration
has been implemented: the emitted bounds still use one pooled empirical radius
per signal and forecast run. The next Phase 2 gate is to implement and test
lead-time-specific calibration using calibration folds only, with minimum
sample counts and an explicit pooled-radius fallback, then compare coverage,
mean width, and Winkler-style score against this exact-head baseline.


## Verification update — 2026-12-21 PR checks

The branch revision `58ea7840f437fd1e2e0fd8eaedadbbee29a2b277` has
**7/7 PR-triggered workflows successful** (workflow-run records queried by
this exact commit SHA): Python unit tests, dependency audit, RO simulation,
Windows telemetry gateway, container web smoke, Page05 responsive layout,
and the existing Nan'ao regression. Nan'ao remains regression-only.

No push-triggered OPSD workflow run was returned for this documentation
revision. Therefore the AT / DE_LU public-data evidence remains tied to the
previously verified forecast-code revision `7d091da`; this documentation-only
commit does not establish a new public-data backtest. The next gate remains a
same-revision OPSD run followed by inspection of both regional reports and
artifacts. Lead-time-specific interval calibration is still unimplemented;
current bounds remain pooled empirical planning bands.


## Verification update — 2026-12-21 exact-head OPSD run

The push-triggered OPSD workflow for exact branch HEAD
`f2091df715143f768b1abeecb11f7e91f40484ef` completed successfully:
[run 50730805066](https://github.com/HaochuanLin/islandOS/actions/runs/50730805066).

- Full Python suite: **1,737 passed, 4 skipped, 155 warnings, 589 subtests passed** in 127.90 seconds (Python 3.11); compileall also passed.
- AT and DE_LU public backtests both passed their data download, contiguous-window selection, rolling-origin evaluation, report validation, and artifact upload steps.
- AT artifact ID: `17407698627`, 506,770 bytes; uploaded ZIP digest
  `c1cae6eb23f8b9b12870c30cbe7046ad4f7b4ad3c9e1d7a4884faa04e814d235`.
- DE_LU artifact ID: `17408960825`, 537,696 bytes; uploaded ZIP digest
  `1642e6ce1fa6433f9f6c04bf473ca0dcd2c3fe3c6f8b6dfcbf3f370ec79684e6`.

Final 168-hour holdout results:

| Region | Signal | Selected model | MAE | RMSE | Bias (prediction − actual) | Pooled-band coverage |
|---|---|---|---:|---:|---:|---:|
| AT | Load | Seasonal Naive | 916,982 kW | 1,079,270 kW | −736,006 kW | 88.69% |
| AT | Solar | Seasonal Naive | 15,166.7 kW | 27,640.1 kW | −3,226.19 kW | 87.50% |
| AT | Wind | Ridge lag-only | 306,998 kW | 371,953 kW | −2,051.96 kW | 100.00% |
| AT | Price | Seasonal Naive | 0.00444643 EUR/kWh | 0.00519673 EUR/kWh | −0.000732143 EUR/kWh | 100.00% |
| DE_LU | Load | Seasonal Naive | 4,846,620 kW | 5,487,020 kW | −2,997,040 kW | 100.00% |
| DE_LU | Solar | Seasonal Naive | 5,117,140 kW | 8,383,390 kW | −5,117,140 kW | 61.31% |
| DE_LU | Wind | Recent Mean | 9,699,020 kW | 10,792,300 kW | 9,699,020 kW | 97.62% |
| DE_LU | Price | Ridge lag-only | 0.0143779 EUR/kWh | 0.0176828 EUR/kWh | 0.0142551 EUR/kWh | 94.64% |

Seasonal diagnostics remain uneven: AT wind summer 2015 coverage was 16.07%; AT price autumn 2015 was 68.45%; DE_LU load summer 2019 was 64.88%; and DE_LU price winter 2020 was 42.26%. The workflow reports public historical regional aggregates, with site telemetry and customer savings explicitly false. These results do not establish site accuracy, dispatch feasibility, or customer savings.

The PR-triggered workflows for this same HEAD also completed **7/7 successfully**. The branch remains Draft and unmerged. Emitted bounds remain pooled empirical planning bands; lead-time-specific calibration is not implemented.


## Verification update — 2026-12-24 dependency-audit investigation

The latest inspected feature-branch revision is
`d78cbfbd047200f42a076113953b8b115b289871`. Its PR-triggered checks are
**6/7 successful**: Python unit tests, RO simulation, Windows telemetry
gateway, container web smoke, Page05 responsive layout, and the existing
Nan'ao regression passed. The Python dependency audit failed; Nan'ao remains
regression-only.

The failed audit run is
[50973973648](https://github.com/HaochuanLin/islandOS/actions/runs/50973973648).
Job-level inspection shows:
- `requirements-deep-learning.txt` audit passed.
- `requirements-windows-packaging.lock` audit passed.
- `requirements-ml.lock` audit passed.
- `requirements-ci.lock` and `requirements-runtime.lock` audits failed.
- Each failing pip-audit invocation retried three times and consistently
  reported one known vulnerability; this is not a transient runner failure.

Both affected lockfiles currently pin `pillow==13.0.0`. The upstream reviewed
advisory [GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)
was published on 2026-12-22, marks versions through 13.0.0 affected, and
currently lists **no patched PyPI version**. The issue is a process-availability
failure in ImageMath integer division/modulo for the `INT32_MIN / -1` edge
case. The upstream fix commit is
[f1d7ae1](https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08),
but a source commit is not a released, auditable wheel.

Do not blindly bump Pillow to an unverified version, silently suppress the
audit, or describe the vulnerability as fixed. A narrowly scoped temporary
ignore is only acceptable if CI also has a guard that fails when the advisory
is withdrawn, a fixed version becomes available, or the Pillow pin changes;
the ignore and removal must be coupled to the eventual verified upgrade.
No dependency pins or audit policy were changed in this update.

The same-revision push-triggered OPSD run
[50973970410](https://github.com/HaochuanLin/islandOS/actions/runs/50973970410)
completed successfully: Full Python Suite, AT, and DE_LU jobs passed. The
PR-triggered Python suite reports **1,737 passed, 4 skipped, 155 warnings,
589 subtests passed**. Thus the current verified gate is OPSD 3/3 and PR
checks 6/7, with dependency audit as the sole observed PR-check blocker.

This is public historical regional evaluation only. It does not establish
measured-site accuracy, dispatch feasibility, deployment readiness, or
customer savings. Lead-time-specific interval calibration remains
unimplemented; emitted bounds are still pooled empirical planning bands.

## Lead-time calibration experiment contract — 2027-01-01

The current implementation still emits one pooled empirical absolute-error
radius per signal and forecast run. The lead-time buckets in holdout reports
are diagnostic only. The following is the acceptance contract for the next
Phase 2 experiment; it does not describe functionality already implemented.

- Use the existing disjoint rolling calibration folds only. Candidate-selection
  folds, calibration folds, final chronological holdout, and seasonal holdouts
  must remain separated under the existing protocol.
- Assign calibration residuals by forecast lead (1–24 h, 25–72 h, and
  73–168 h). Do not mix residuals from different lead buckets when a
  bucket-specific radius is estimable.
- For each signal and bucket, sort absolute calibration residuals and select
  the finite-sample empirical quantile at the configured nominal level using
  rank `min(n, ceil((n + 1) * nominal_coverage))`. Record the exact convention
  in report metadata; this is an empirical order statistic, not a conformal
  guarantee for serially dependent or non-stationary time series.
- Require at least 24 calibration residuals in a bucket before using its
  bucket-specific radius. Below that threshold, use the signal-level pooled
  calibration radius and explicitly report `fallback_used`, the observed
  bucket sample count, the threshold, and the fallback source.
- Keep lower bounds physically valid where the signal contract requires
  non-negative values. Do not silently clip upper bounds or change point
  forecasts as part of interval calibration.
- Report, for every signal and lead bucket, sample count, radius, fallback
  status, empirical coverage, mean width, lower/upper miss counts, and
  Winkler-style interval score. Compare against the existing pooled-radius
  baseline on identical timestamps and calibration folds.
- Add deterministic unit tests for exact quantile ranks, empty/sparse buckets,
  fallback provenance, bucket boundaries, non-negative lower bounds, and
  holdout non-leakage. Add OPSD artifact validation for the new schema before
  treating a regional run as successful evidence.

The 24-sample threshold is a minimum-data guard, not a statistical guarantee.
If any bucket falls back, the report must make that visible rather than
presenting the pooled radius as lead-specific calibration. This experiment
must not change the default application forecast or planning economics until
the same-head tests and public-history evidence have been reviewed.
