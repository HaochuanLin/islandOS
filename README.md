# islandOS

<p align="center">
  <strong>From Energy Data to Intelligent Decisions.</strong><br>
  AI-assisted energy and resource coordination for energy-constrained regions and distributed infrastructure.
</p>

<p align="center">
  <a href="https://github.com/HaochuanLin/islandOS/actions/workflows/python-unit-tests.yml"><img src="https://github.com/HaochuanLin/islandOS/actions/workflows/python-unit-tests.yml/badge.svg?branch=main" alt="Python unit tests"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/status-research%20prototype-orange" alt="Research prototype">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT license">
</p>

<p align="center">
  <a href="https://islandos.streamlit.app/">Live demo</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#technical-documentation">Documentation</a> ·
  <a href="#evidence-and-limitations">Limitations</a>
</p>

<p align="center">
  <img src="docs/evidence/public-deploy-8966540/05-decision-dashboard.png" alt="Page 05, the customer decision dashboard: recommended policy, estimated 24-hour energy cost, unserved energy and modelled cost difference against grid-first, above which the page prints input provenance and shared history identity." width="100%">
</p>

*Page 05, the customer decision dashboard, as it runs on the public demo. Every result carries its provenance, run identity and a cost disclaimer; default inputs are synthetic.*

islandOS is an **AI-assisted, simulation-first energy and resource coordination decision-support platform** for energy-constrained regions and distributed infrastructure. It brings energy supply, demand, equipment, operating constraints, and resource requirements into a common workflow so users can examine future conditions, compare operating alternatives, and review explainable recommendations.

Here, AI refers primarily to forecasting, uncertainty analysis, and optimization. Language models may assist with interaction or explanation, but do not replace data validation, physical models, or constraint enforcement.

> **Current scope:** islandOS is an early-stage research prototype. Its five-step workflow is the product direction; individual modules have different maturity levels. It is not a deployed plant controller, and it does not autonomously operate physical equipment.

## At a glance

| | |
| --- | --- |
| **What it is** | Simulation-first decision support for energy-constrained regions: energy, water, storage and flexible loads in one operating workflow |
| **Status** | Early-stage research prototype. The first implementation slice of all ten numbered engineering stages is on `main`; no production deployment, field validation or equipment control |
| **Interactive demo** | [islandos.streamlit.app](https://islandos.streamlit.app/) — synthetic scenario, or your own hourly CSV |
| **Stack** | Python 3.11+ · Streamlit 1.66 · pandas 3.1 / NumPy 2.4 / SciPy 1.17 (HiGHS) · SQLite · React 19 + TypeScript 5.8 + Vite 6 |
| **Verification** | pytest suite plus 12 GitHub Actions workflows (unit, RO, page-05 responsive, frontend, dependency audit, hosted-app health, Windows gateway build, release candidate) |
| **License** | MIT |

## The five-step decision workflow

<p align="center">
  <img src="assets/islandos_workflow_2026_v2.svg" alt="islandOS five-step workflow: INPUT validates data and assets, FORECAST estimates future conditions, COORDINATE generates resource schedules, COMPARE evaluates trade-offs, and DECIDE supports human review." width="100%">
</p>

*The five steps define the product workflow; selected offline paths are implemented while other capabilities remain experimental or planned. The diagram does not imply that every step is fully integrated, nor does it imply live equipment control, production deployment, or site validation.*

1. **INPUT** — organize energy supply, demand, assets, resources, operating constraints, data quality, and provenance.
2. **FORECAST** — estimate future signals using documented statistical or experimental model candidates. Chronological replay and model provenance are available; site-specific accuracy is not established.
3. **COORDINATE** — evaluate bounded schedules across supported resources and flexible loads under explicit modelled constraints. Current coverage is limited; a heuristic is not a guaranteed global optimum.
4. **COMPARE** — compare baselines and candidate scenarios using declared service, cost, reliability, resource-use, and sensitivity assumptions. Withhold savings claims when service equivalence is not established.
5. **DECIDE** — present rationale, assumptions, risks, model provenance, and auditable outputs for human review. Local reference API and read-only telemetry foundations are not a public production service.

The workflow is designed to be extensible across use cases such as remote microgrids, essential water services, storage, flexible loads, and other distributed infrastructure. These are potential application areas, not claims of validated deployments.

## Screenshots

<p align="center">
  <img src="docs/evidence/public-deploy-8966540/06-joint-optimizer.png" width="49%" alt="Page 06, the forecast-led joint resource optimizer: prediction engine table with rolling-origin MAE and RMSE per signal, plus the physical-audit status line.">
  <img src="docs/evidence/public-deploy-8966540/09-device-planner.png" width="49%" alt="Page 09, the device flexibility planner: task schedules for critical, semi-flexible and fully flexible loads against the shared energy accounting.">
</p>

*Left: Page 06, forecast-led joint resource optimizer — aligned forecasts in, battery/diesel schedule search out, with the per-signal backtest table and the "ready for human review, nothing authorized" status. Right: Page 09, device flexibility planner — critical, semi-flexible and fully flexible tasks scheduled on the same PV/wind/grid/battery/diesel accounting.*

<p align="center">
  <img src="docs/evidence/react-console/01-signed-in.png" width="82%" alt="The React + TypeScript customer console: tenant-scoped sites, read-only telemetry and owner-managed invitations, running against the loopback reference API.">
</p>

*The React + TypeScript customer console, running against the loopback reference API: tenant-scoped sites, read-only telemetry, and owner-managed membership and invitations. It is a local reference service — not production identity infrastructure, and it holds no device-write capability.*

## Try the interactive demo

**[Open the public islandOS demo](https://islandos.streamlit.app/)** — an interactive planning and simulation prototype.

You can explore the built-in synthetic scenario or upload hourly data, adjust selected equipment and storage assumptions, compare operating strategies, inspect hourly outcomes, and export results.

**No site data yet?** The built-in example is synthetic and intended for exploration. Uploaded data is analyzed as supplied; the app does not establish that it is accurate or representative of a real site.

## What works today

**Implemented on `main`**

- **Interactive Streamlit application** — energy–water screening, price-aware flexible-load optimization, a forecast-led joint battery/diesel decision page (synthetic or user-supplied hourly history), and a device-level flexibility planner for critical, semi-flexible and fully-flexible tasks. The joint optimizer uses the same canonical forecast signal catalog as customer data onboarding.
- **Replayable device schedules** — device task schedules replay through the shared PV/wind/grid/battery/diesel energy accounting and compare against an earliest-feasible reference under identical service requirements. The comparison and per-device hourly CSV are synthetic planning evidence, not measured savings.
- **Deterministic microgrid accounting** — an integrated baseline for selected PV, wind, battery, grid, backup, RO, and water-inventory flows.
- **Data and workspace foundations** — rule-based strategy comparisons, hourly audit outputs, CSV/XLSX onboarding, a local-first site workspace, versioned asset records, source hashes, immutable run manifests, append-only audit history, verified whole-workspace SQLite backup/restore, and a unified multi-domain forecast catalog with a replaceable candidate engine.
- **Offline forecast-to-dispatch workflow** — model provenance, chronological backtests, service-equivalence-gated cost comparison, and a JSON decision audit. Optional flexible-load forecasts can be scheduled jointly with battery/diesel; water-demand forecasts can be translated into reserve-constrained RO electrical demand before dispatch optimization.
- **Local reference API** — versioned, tenant-scoped identity and site records with read-only telemetry; local SQLite only, loopback-only, no device writes.
- **Telemetry gateway** — local and read-only, with versioned vendor-field/unit mappings, bounded JSON ingress, optional bearer-token protection, strict timestamp/freshness validation, and offline replay. A normalized sensor contract rejects future-dated samples and quarantines duplicate batch identities.
- **Shadow Mode comparison** — read-only comparison and JSON replay with tolerance/deviation/blocked outcomes and audit digests; production configuration preflight rejects unsafe origin allowlists and always withholds operational approval. These are deployment-readiness foundations, not live hardware connectivity or production authorization.
- **React customer console foundation** — sign-in, tenant-scoped sites, site creation, latest telemetry and notifications, plus owner-managed membership, invitations, role changes and removal. The API behind it remains a loopback-only local reference service, not production identity infrastructure.
- **Local deployment CLI** — `python tools/islandos_local.py doctor|up|status|down` for the existing loopback Streamlit Compose demo; it is not yet an installer for the complete React + API stack.
- **Shadow Mode evidence ledger** — persistent, read-only SQLite ledger with report-digest validation, duplicate prevention, SHA-256 hash-chain verification, and per-site queries.
- **Supervised-trial review gate** — fail-closed review-package gate requiring evidence, interlock/isolation, rollback, emergency/stop procedures, and distinct approvals. It never grants operational authority or enables device writes.

**Experimental**

- **Rolling-horizon dispatch** and candidate-search workflows.
- **Price-aware flexible-load scheduling** — a transparent hourly tariff-forecast baseline and a linear-programming optimizer. The interactive page supports scenario CSV import, a seasonal-naive tariff forecast, and equal-energy cost comparison; this remains an experimental baseline, not a trained market model. Run the synthetic optimizer example with `python examples/price_aware_flexible_load_demo.py`.
- **Forecasting baselines** — replaceable plug-in interfaces with separate model evaluation experiments. An optional Random Forest candidate is available through the prediction engine and is evaluated with chronological backtesting; it is not yet exposed as a selector in the public Streamlit workflow and carries no site-validated accuracy claim.
- **Research scopes** — forecast uncertainty and robust dispatch, alternative optimizers, public-data/site validation, and device-vendor adapter experiments.

**Still planned / not yet established**

- Forecast accuracy validated on measured data for a named customer site, with calibrated uncertainty and transfer testing.
- A broad optimizer covering additional asset classes (for example thermal storage, pumping, process backlog and richer network constraints) with consistently propagated uncertainty.
- Production-grade managed database/object storage, TLS, secrets management, security review, backup/restore and operational monitoring.
- Customer usability evidence and verified site economics from a real decision owner.

The first implementation slice of all ten numbered engineering stages is merged into `main`. The follow-on G–K delivery added an opt-in Random Forest candidate and an equipment-aware flexibility demonstration; see the [G–K closeout and remaining-gates record](docs/STAGES_G_K_EXECUTION_PLAN.md), [device flexibility scope](docs/STAGE_H_DEVICE_FLEXIBILITY.md), [device dispatch integration](docs/STAGE_I_DEVICE_TASK_DISPATCH.md), and [release/video runbook](docs/STAGE_K_RELEASE_AND_VIDEO_RUNBOOK.md) for exact scope and limitations. This is a software-foundation milestone, not completion of production or field-acceptance gates. See the [numbered 1–10 engineering closeout](docs/ENGINEERING_STAGES_1_10_CLOSEOUT.md) for merged PRs, current CI evidence and remaining customer/site gates. The earlier [A–F closeout ledger](docs/STAGE_ABC_CLOSEOUT.md) documents a separate historical workstream. Also see the [Product system blueprint](docs/PRODUCT_SYSTEM_BLUEPRINT.md) for maturity definitions and [Experiments and workflows](docs/EXPERIMENTS_AND_WORKFLOWS.md) for research scopes.

## Tech stack

| Layer | What the repository uses |
| --- | --- |
| **UI** | Streamlit 1.66 multi-page shell — `app.py` owns `st.set_page_config` and one `st.navigation` menu; React 19 + TypeScript 5.8 + Vite 6 for the customer console |
| **Analysis** | pandas 3.1, NumPy 2.4, SciPy 1.17: flexible-load LP through `scipy.optimize.linprog`, joint dispatch MILP through `scipy.optimize.milp` (HiGHS) |
| **Storage** | Local SQLite workspaces for sites, asset records, run manifests, audit history and the Shadow Mode evidence ledger; CSV/XLSX onboarding through openpyxl 3.1 |
| **Services** | Loopback-only reference API and read-only telemetry gateway on the Python standard-library HTTP server — no web framework, no cloud dependency |
| **Packaging** | Docker Compose demo driven by `tools/islandos_local.py`; Windows gateway and demo helpers under `packaging/` |
| **CI** | 12 GitHub Actions workflows, with pinned runtime (`requirements-runtime.lock`) and CI (`requirements-ci.lock`) lock files |

## Quick start

Prerequisites: Python 3.11 or newer, Git, and a browser. The default install follows the exact versions in `requirements-runtime.lock` through `requirements.txt`, so a fresh installation is reproducible against the repository's tested runtime set.

```bash
git clone https://github.com/HaochuanLin/islandOS.git
cd islandOS
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501`. For input columns, units, and assumptions, see the [app data guide](docs/ENERGY_WATER_STRATEGY_COMPARISON.md).

If PowerShell refuses to run `Activate.ps1` on Windows (`running scripts is disabled on this system`), allow it for the current session only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Navigation

`app.py` is a thin shell: it owns `st.set_page_config` and one `st.navigation` menu, and does not render any section itself. The eight analysis sections live in `islandos_ui/workspace.py` and are reached through the workspace's own sub-navigation, so there is exactly one sidebar.

| Menu group | Pages |
| --- | --- |
| Decision workspace | Workspace (all eight sections: overview, data onboarding, forecast lab, flexible-load cost optimizer, strategy simulator, microgrid screening, historical RO baseline, data guide) |
| Customer views | Decision dashboard, joint resource optimizer, device flexibility planner |
| Experimental | Rolling horizon lab (research view, synthetic inputs) |
| Local deployment only | Customer workspace, site workspace — registered only when a local deployment is configured |

The local-only pages are hidden in the hosted demo because they can only work against local services:

```bash
# site workspace (local SQLite workspace, no API required)
ISLANDOS_ENABLE_LOCAL_WORKSPACE=1 streamlit run app.py

# customer workspace (needs the loopback reference API)
streamlit run app.py                       # terminal 1: python -m islandos_service_api --port 8766
ISLANDOS_API_BASE_URL=http://127.0.0.1:8766 streamlit run app.py   # terminal 2
```

Setting either variable adds the "Local deployment only" group; without them the public menu contains no dead entries. See [local site workspace](docs/SITE_WORKSPACE.md) and [local customer workspace UI](docs/STAGE_E_LOCAL_CUSTOMER_WORKSPACE_UI.md).

## Repository structure

```text
islandOS/
├── app.py                  # Streamlit entry point: page config and the single navigation menu
├── islandos_ui/            # The Streamlit decision workspace (eight analysis sections)
├── islandos_service_api.py # Loopback-only local reference API
├── frontend/               # React + TypeScript customer-console foundation
├── islandos_core/          # Shared data, forecast, optimization, audit and safety logic
├── islandos_sensors/       # Sensor contracts and telemetry interfaces
├── optimization/           # Optimization algorithms
├── pages/                  # Additional Streamlit decision/workspace pages
├── tools/                  # CLI utilities, including local demo deployment
├── data/                   # Example data and input templates
├── config/ and configs/    # Example site/device configurations
├── experiments/            # Research experiments and benchmarks
├── tests/                  # Automated tests
├── docs/                   # Architecture, guides, acceptance and evidence
├── packaging/              # Windows gateway/demo launch helpers
├── assets/                 # Static images and diagrams
└── .github/workflows/      # Automated checks
```

Some legacy Python entry points remain in the repository root for compatibility with existing commands, imports, and deployment workflows. New reusable code should be placed in the appropriate module directory. See the [full repository map](docs/REPOSITORY_MAP.md).

## Technical documentation

| Start with | What it covers |
|---|---|
| [Integration contract](INTEGRATION.md) | Field-level data contract between prediction, optimization, economics and decision: schemas, units, timestamp rules, producer/consumer map, fail-closed behaviour and known gaps |
| [Contract viewer](frontend/README.md) | Local read-only viewer for 05/06/09 downloads and `GET /contracts`: how to open it, what it shows, and why it neither computes nor writes |
| [Product system blueprint](docs/PRODUCT_SYSTEM_BLUEPRINT.md) | Five-step product workflow, internal architecture mapping, current implementation, and maturity boundaries |
| [AI architecture](docs/AI_ARCHITECTURE.md) | Forecasting, coordination, comparison, maturity labels and technical guardrails |
| [Repository map](docs/REPOSITORY_MAP.md) | Where code, experiments, tests, and documentation live |
| [Repository convergence audit](docs/REPOSITORY_CONVERGENCE_AUDIT_2026-11-14.md) | Branch/PR reconciliation, application call paths, overlapping modules, and staged consolidation plan |
| [Experiments and workflows](docs/EXPERIMENTS_AND_WORKFLOWS.md) | Runnable research commands and benchmark procedures |
| [Integrated microgrid model](docs/INTEGRATED_MICROGRID_MODEL.md) | Physical accounting assumptions and model scope |
| [Synthetic impact scenario](docs/IMPACT_SCENARIO.md) | Fixed-timetable vs coordinated RO on a synthetic off-grid island, judged fairly on diesel, CO2, water service and brine; finds no clear benefit on this island |
| [Forecasting baseline](docs/SCENARIO_FORECASTING_BASELINE.md) | Current transparent forecast baseline and evaluation boundary |
| [Price-aware flexible-load scheduling](docs/PRICE_AWARE_FLEXIBLE_LOAD_SCHEDULING.md) | Experimental hourly tariff baseline, tariff-to-optimizer workflow, continuous-load LP, and limitations |
| [SIC reference migration assessment](docs/SIC_REFERENCE_MIGRATION_ASSESSMENT.md) | What was learned from the SIC repositories, what was adopted, and what is deliberately deferred |
| [Productization roadmap](docs/PRODUCTIZATION_ROADMAP.md) | Product phases, customer discovery, economics, and exit gates |
| [Engineering stages 1–10 closeout](docs/ENGINEERING_STAGES_1_10_CLOSEOUT.md) | Merged implementation slices, CI evidence, and remaining customer/site gates |
| [Phase 4 customer dashboard](docs/PHASE4_CUSTOMER_DECISION_DASHBOARD.md) | Forecast-led customer decision view and scope boundaries |
| [Phase 4 customer data onboarding](docs/PHASE4_CUSTOMER_DATA_ONBOARDING.md) | Hourly CSV schema, validation, provenance, and hosted-upload privacy |
| [Phase 4 investment economics](docs/PHASE4_CUSTOMER_INVESTMENT_ECONOMICS.md) | Customer-entered CAPEX, O&M, NPV, payback, replacement, and sensitivity screening |
| [Engineering maturity roadmap](docs/ENGINEERING_MATURITY_ROADMAP.md) | Evidence requirements and delivery gates |
| [Deployment guide](docs/DEMO_DEPLOYMENT.md) | Local deployment, health checks, and operational boundaries |
| [Site workspace guide](docs/SITE_WORKSPACE.md) | Local projects, site profiles, equipment records, source retention, and portable project packages |
| [Stage 3 prediction engine](docs/STAGE_3_PREDICTION_ENGINE.md) | Aligned multi-signal forecasts, model eligibility, uncertainty bands, and reproducible evidence bundles |
| [Stage 4 multi-resource coordination](docs/STAGE_4_MULTI_RESOURCE_COORDINATION.md) | Battery, diesel, flexible load, RO water service, forecast stress cases, and automatic RO policy comparison |
| [Stage 5 customer economics](docs/STAGE_5_CUSTOMER_ECONOMICS.md) | NPV, cashflow, payback, break-even, sensitivity and service-equivalence safeguards |
| [Stage 6 React customer frontend](docs/STAGE_6_CUSTOMER_FRONTEND.md) | React console scope, local API setup and frontend security boundaries |
| [Stage 7 customer workflows](docs/STAGE_7_CUSTOMER_WORKFLOWS.md) | Tenant membership, owner invitations, role changes and current identity limitations |
| [Stage 8 deployment onboarding](docs/STAGE_8_DEPLOYMENT_ONBOARDING.md) | Local CLI commands, Compose workflow and deployment limits |
| [Stage 9 Shadow Mode evidence](docs/STAGE_9_SHADOW_EVIDENCE.md) | Persistent SQLite evidence ledger, digest/hash-chain verification and no-write boundary |
| [Stage 10 safety governance](docs/STAGE_10_SAFETY_GOVERNANCE.md) | Fail-closed supervised-trial review package and operational authorization boundary |

The earlier RO simulation screenshot has been retained as a historical example in [Early RO simulation demo](docs/EARLY_RO_SIMULATION_DEMO.md); it is not the product workflow diagram.

## Evidence and limitations

- Built-in demo inputs are synthetic unless explicitly identified otherwise.
- Public datasets from other locations can test data pipelines and evaluation methods; they do not establish performance at an island or customer site.
- Physical models simplify real equipment and do not include all electrical-network, protection, dynamics, or plant-safety behavior.
- Forecast scores are dataset- and time-window-specific; transfer to a new site must be tested.
- Optimization outputs are candidate comparisons under declared assumptions, not certified schedules or guaranteed savings.
- No field-proven customer savings, commercial deployment, or autonomous equipment control is claimed.

## Development and tests

Contributions are welcome. Please keep data provenance, units, assumptions, and maturity labels explicit. Compare complex models against transparent baselines and add tests for behavior changes.

For development and tests, install the exact CI/development lock (it includes pytest and the tools used by automated checks):

```bash
python -m pip install -r requirements-ci.lock
python -m pip check
python -m compileall -q .
python -m pytest -q
```

The smaller runtime installation is sufficient to launch the app; the CI lock is intended for contributors and verification.

Passing tests verify software behavior, not forecast accuracy, engineering feasibility, safety, or real-world benefits.

## Experimental pilot

Nan'ao is a historical, bounded experimental scenario only; it is not the islandOS product identity or a validated customer deployment. The archived seed-20261021 CSV/JSON outputs are superseded historical artifacts and must not be used as current product results. The active Nan'ao regression script and test remain for reproducibility; all scenario assumptions are unmeasured.

## License

MIT — see [LICENSE](LICENSE).
