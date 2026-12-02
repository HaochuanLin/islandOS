"""Page05 grid-first reference-cost copy and its existing eligibility gates.

The sentence is explanatory only. These tests drive the real page through
AppTest, mutate the simulated gate outputs, and assert that the sentence never
appears when comparison evidence is invalid.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

REPO_ROOT = Path(__file__).resolve().parents[1]
PAGE = REPO_ROOT / "pages" / "05_Customer_Decision_Dashboard.py"

REFERENCE_CAPTION = (
    "Modeled 24-hour energy cost: 35.07 USD grid-first reference vs "
    "24.52 USD Battery First — 10.55 USD lower under the same modeled service. "
    "This is an estimate, not a measured or guaranteed customer saving."
)
PROTECTED_VALUES = {
    "Recommended policy": "Battery First",
    "Estimated 24h energy cost": "24.52 USD",
    "Unmet energy": "0.00 kWh",
    "Modeled cost difference vs grid\u2011first": "10.55 USD",
    "Net present value": "21,302 USD",
    "Simple payback": "6.0 years",
    "Discounted payback": "8.5 years",
    "Break-even annual energy saving": "32,825 USD",
}


def _captions(app: AppTest) -> list[str]:
    return [str(item.value) for item in app.get("caption")]


def _metric_values(app: AppTest) -> dict[str, str]:
    return {metric.label: metric.value for metric in app.metric}


def _render(
    monkeypatch: pytest.MonkeyPatch,
    *,
    economics_updates: dict[str, object] | None = None,
    bad_reference: object = ...,
) -> AppTest:
    from islandos_core import app_view_models, run_orchestration

    original_run = run_orchestration.run_customer_dashboard

    def run_with_economics(*args, **kwargs):
        outputs = original_run(*args, **kwargs)
        if economics_updates:
            outputs["economics"] = {**outputs["economics"], **economics_updates}
        return outputs

    monkeypatch.setattr(run_orchestration, "run_customer_dashboard", run_with_economics)

    if bad_reference is not ...:
        original_summary = app_view_models.build_run_result_summary

        def summary_with_bad_reference(*args, **kwargs):
            view = original_summary(*args, **kwargs)
            view["grid_first_estimated_24h_energy_cost"] = bad_reference
            return view

        monkeypatch.setattr(
            app_view_models, "build_run_result_summary", summary_with_bad_reference
        )

    app = AppTest.from_file(str(PAGE), default_timeout=180).run()
    assert not app.exception, "page 05 raised: " + "\n".join(str(e) for e in app.exception)
    return app


def _matching_reference_captions(app: AppTest) -> list[str]:
    return [caption for caption in _captions(app) if caption.startswith("Modeled 24-hour energy cost:")]


def test_valid_comparison_renders_one_exact_explanatory_sentence(monkeypatch):
    app = _render(monkeypatch)
    matches = _matching_reference_captions(app)

    assert matches == [REFERENCE_CAPTION]

    # The sentence is copy, not a fifth metric.
    assert "Grid-first reference cost" not in _metric_values(app)


def test_service_equivalence_failure_hides_sentence_and_withholds(monkeypatch):
    app = _render(monkeypatch, economics_updates={"service_equivalent": False})
    matches = _matching_reference_captions(app)
    values = _metric_values(app)

    assert matches == []
    assert values["Customer savings claim"] == "Withheld"
    assert "does not deliver service equivalent" in "\n".join(
        str(item.value) for item in app.warning
    )


def test_invalid_cost_comparison_hides_sentence_and_withholds(monkeypatch):
    app = _render(monkeypatch, economics_updates={"cost_comparison_valid": False})
    matches = _matching_reference_captions(app)
    values = _metric_values(app)

    assert matches == []
    assert values["Customer savings claim"] == "Withheld"


@pytest.mark.parametrize("bad_reference", [None, float("nan"), float("inf"), "35.07"])
def test_missing_or_invalid_reference_cost_hides_sentence(
    monkeypatch, bad_reference
):
    app = _render(monkeypatch, bad_reference=bad_reference)

    assert _matching_reference_captions(app) == []
    assert "35.07 USD" not in "\n".join(_captions(app))


def test_all_protected_values_still_render(monkeypatch):
    values = _metric_values(_render(monkeypatch))

    for label, expected in PROTECTED_VALUES.items():
        assert values[label] == expected
    assert "35.07 USD" not in values.values()
