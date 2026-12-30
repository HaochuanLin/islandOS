# Phase 2 verification update — 2026-12-30

## Current pull request state

- Active Phase 2 PR: [#377](https://github.com/HaochuanLin/islandOS/pull/377), open and Draft.
- Branch: `feat/phase2-ridge-canonical-candidate`.
- Exact inspected head: `5f4dd065d8499173c46acd8abacce0004d70c416`.
- Base: `main`; the PR metadata reports 144 commits ahead and 2 behind at the time of inspection.
- PR #200 is already merged; it is not the active development PR.

## Exact-head PR checks

The seven pull-request workflow runs associated with head `5f4dd065d8499173c46acd8abacce0004d70c416` completed successfully:

- Python unit tests: **1,742 passed, 4 skipped, 155 warnings, 589 subtests passed**; Python 3.11.18; 101.44 seconds.
- Python dependency audit: all five lock/dependency targets passed, including the temporary Pillow advisory guard.
- RO simulation, Windows telemetry gateway, container web smoke, Page05 responsive layout, and the existing Nan'ao regression: all passed. Nan'ao is regression coverage only and is not product scope.

The successful runs are recorded in the PR check set associated with the exact head. The Python log also confirms 65 exact CI pins, 5 exact ML pins, `pip check`, and `compileall` succeeded.

## Public-data evidence boundary

The most recent OPSD workflow currently discoverable for this branch is run [#46811028780](https://github.com/HaochuanLin/islandOS/actions/runs/46811028780), evaluated at the earlier code head `fe375abbcd735b33cf08ce3d6746d0d4d02ec42c`, not the current PR head.

- Full Python suite, AT backtest, and DE_LU backtest all succeeded on that earlier head.
- AT artifact: `15571271425`, 506,859 bytes, SHA-256 `9d167b9a20283d443f9dc809c73af3c0d3ce3dc984fbb0b76a3c5b2216dc4f84`.
- DE_LU artifact: `15570353713`, 537,696 bytes, SHA-256 `9026aa6cb656d8d8a1250a70d6f99607ece946e9df84ddd2dca76a62edbd8b53`.

No push-triggered OPSD run was returned for exact head `5f4dd06` in this inspection. Therefore these earlier artifacts must not be presented as current-head evidence. The exact-head public historical backtest gate remains open until the workflow is triggered and both new regional artifacts are inspected.

## Pillow advisory status

The GitHub-reviewed advisory [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9), updated 2026-12-22, still lists Pillow `<=13.0.0` as affected and **no patched PyPI version**. Keep the current exception narrow and fail-closed; do not claim the Pillow vulnerability is fixed. Re-check the official advisory and released wheels before removing the guard or changing pins.

## Remaining Phase 2 gates

1. Trigger and inspect exact-head AT and DE_LU OPSD artifacts.
2. Implement lead-time-specific empirical interval radii using calibration folds only, with minimum sample counts and an explicit pooled-radius fallback.
3. Compare pooled versus lead-time-specific intervals by signal, season, and lead bucket using coverage, mean width, and Winkler-style score; preserve untouched final and seasonal holdouts.
4. Keep `PlanningForecast` provenance, units, UTC target grid, and uncertainty semantics explicit. Do not connect it to the physical optimizer or claim customer savings until a separately tested dispatch/economic replay exists.

The PR remains Draft and unmerged. OPSD aggregates are public historical regional data, not measured-site telemetry.
