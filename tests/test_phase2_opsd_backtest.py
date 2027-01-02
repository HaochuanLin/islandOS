"""Tests for canonical-engine evaluation of public OPSD history."""
import math
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from examples.phase2_opsd_backtest import (
    _canonical_prediction_report,
    _canonical_seasonal_holdout_report,
    _canonicalize_opsd_history,
    _prefix_opsd_dataset,
    _score_holdout,
    _score_interval_coverage,
    _seasonal_holdout_windows,
    build_parser,
)


def _dataset(count=120):
    start = datetime(2020, 1, 1, tzinfo=timezone.utc)
    return SimpleNamespace(
        timestamps=tuple(start + timedelta(hours=index) for index in range(count)),
        history={
            "load": tuple(1.0 + (index % 24) * 0.01 for index in range(count)),
            "solar": tuple(max(0.0, 0.5 + 0.4 * ((index % 24) / 12 - 1)) for index in range(count)),
            "wind": tuple(0.3 + (index % 7) * 0.01 for index in range(count)),
            "price": tuple(-10.0 if index % 24 < 3 else 40.0 for index in range(count)),
        },
        units={"load": "MW", "solar": "MW", "wind": "MW", "price": "EUR/MWh"},
        source_columns={
            "load": "AT_load_actual_entsoe_transparency",
            "solar": "AT_solar_generation_actual",
            "wind": "AT_wind_generation_actual",
            "price": "AT_price_day_ahead",
        },
        region_code="AT",
        source_name="Open Power System Data",
        source_version="2020-10-06",
        source_url="https://data.open-power-system-data.org/time_series/2020-10-06/",
        attribution="OPSD public historical data",
        data_sha256="a" * 64,
    )


def test_opsd_units_are_explicitly_converted_to_canonical_site_units():
    history, units, mapping = _canonicalize_opsd_history(_dataset(count=4))

    assert history["load_kw"] == pytest.approx((1000.0, 1010.0, 1020.0, 1030.0))
    assert history["tariff_per_kwh"] == pytest.approx((-0.01, -0.01, -0.01, 0.04))
    assert units == {
        "load_kw": "kW",
        "pv_power_kw": "kW",
        "wind_power_kw": "kW",
        "tariff_per_kwh": "EUR/kWh",
    }
    assert mapping["load"]["multiplier"] == 1000.0
    assert mapping["price"]["multiplier"] == 0.001


def test_opsd_canonicalization_rejects_unexpected_source_units():
    dataset = _dataset(count=4)
    dataset.units["load"] = "kW"

    with pytest.raises(ValueError, match="source unit mismatch"):
        _canonicalize_opsd_history(dataset)


def test_opsd_canonicalization_rejects_unknown_source_signal():
    dataset = _dataset(count=4)
    dataset.history = {"unmapped_signal": (1.0, 2.0, 3.0, 4.0)}
    dataset.units = {"unmapped_signal": "MW"}

    with pytest.raises(ValueError, match="unsupported OPSD signal"):
        _canonicalize_opsd_history(dataset)


def test_canonical_report_exposes_disjoint_interval_calibration_when_history_allows():
    report = _canonical_prediction_report(
        _dataset(count=240),
        forecast_horizon=6,
        rolling_horizons=(1, 6),
        max_rolling_folds=4,
    )

    for signal in report["signals"].values():
        selection = signal["interval_selection_fold_indices"]
        calibration = signal["interval_calibration_fold_indices"]
        assert signal["interval_calibration_mode"] == "disjoint_rolling_folds"
        assert len(selection) == 2
        assert len(calibration) == 2
        assert set(selection).isdisjoint(calibration)
        assert signal["interval_calibration_samples"] == 12


def test_holdout_metrics_handle_zero_denominator_without_inventing_wape():
    metrics = _score_holdout((0.0, 0.0), (1.0, -1.0))

    assert metrics["samples"] == 2
    assert metrics["mae"] == pytest.approx(1.0)
    assert metrics["rmse"] == pytest.approx(1.0)
    assert metrics["bias_predicted_minus_actual"] == pytest.approx(0.0)
    assert metrics["wape_percent"] is None


def test_interval_coverage_reports_overall_and_lead_time_buckets():
    points = [
        SimpleNamespace(lower_bound=0.0, predicted_value=1.0, upper_bound=2.0)
        for _ in range(30)
    ]
    actual = [1.0] * 30
    actual[0] = 3.0
    actual[24] = -1.0

    report = _score_interval_coverage(actual, points, nominal_coverage=0.90)

    assert report["method"] == "empirical_coverage_of_precomputed_bounds_on_untouched_holdout"
    assert report["holdout_actuals_used_for_model_selection"] is False
    assert report["holdout_actuals_used_for_interval_construction"] is False
    assert report["nominal_coverage_percent"] == 90.0
    assert report["samples"] == 30
    assert report["covered_samples"] == 28
    assert report["coverage_percent"] == pytest.approx(28 / 30 * 100)
    assert report["coverage_gap_percentage_points"] == pytest.approx(28 / 30 * 100 - 90)
    assert report["below_lower_bound_count"] == 1
    assert report["above_upper_bound_count"] == 1
    assert report["mean_interval_width"] == pytest.approx(2.0)
    assert report["interval_score_method"] == "winkler_style_central_interval_score; descriptive_only"
    # Two one-unit misses each add 2 / (1 - 0.90) = 20 to the width score.
    assert report["mean_interval_score"] == pytest.approx(100.0 / 30.0)
    buckets = report["lead_time_buckets"]
    assert len(buckets) == 2
    assert buckets[0]["lead_start_hour"] == 1
    assert buckets[0]["lead_end_hour"] == 24
    assert buckets[0]["samples"] == 24
    assert buckets[0]["covered_samples"] == 23
    assert buckets[0]["coverage_percent"] == pytest.approx(23 / 24 * 100)
    assert buckets[0]["below_lower_bound_count"] == 0
    assert buckets[0]["above_upper_bound_count"] == 1
    assert buckets[0]["mean_interval_width"] == pytest.approx(2.0)
    assert buckets[0]["mean_interval_score"] == pytest.approx(68.0 / 24.0)
    assert buckets[1]["lead_start_hour"] == 25
    assert buckets[1]["lead_end_hour"] == 30
    assert buckets[1]["samples"] == 6
    assert buckets[1]["covered_samples"] == 5
    assert buckets[1]["coverage_percent"] == pytest.approx(5 / 6 * 100)
    assert buckets[1]["below_lower_bound_count"] == 1
    assert buckets[1]["above_upper_bound_count"] == 0
    assert buckets[1]["mean_interval_width"] == pytest.approx(2.0)
    assert buckets[1]["mean_interval_score"] == pytest.approx(32.0 / 6.0)
    assert report["mean_interval_score"] == pytest.approx(
        sum(bucket["mean_interval_score"] * bucket["samples"] for bucket in buckets) / 30
    )


def test_interval_coverage_rejects_misaligned_or_invalid_bounds():
    with pytest.raises(ValueError, match="equal non-empty lengths"):
        _score_interval_coverage(
            (1.0, 2.0),
            (SimpleNamespace(lower_bound=0.0, predicted_value=1.0, upper_bound=2.0),),
            nominal_coverage=0.90,
        )
    with pytest.raises(ValueError, match="bounds must contain"):
        _score_interval_coverage(
            (1.0,),
            (SimpleNamespace(lower_bound=2.0, predicted_value=1.0, upper_bound=3.0),),
            nominal_coverage=0.90,
        )
    with pytest.raises(ValueError, match="interval width must be finite"):
        _score_interval_coverage(
            (0.0,),
            (SimpleNamespace(lower_bound=-1e308, predicted_value=0.0, upper_bound=1e308),),
            nominal_coverage=0.90,
        )
    with pytest.raises(ValueError, match="nominal_coverage must be between"):
        _score_interval_coverage(
            (1.0,),
            (SimpleNamespace(lower_bound=0.0, predicted_value=1.0, upper_bound=2.0),),
            nominal_coverage=1.0,
        )


def test_public_history_is_evaluated_by_the_canonical_prediction_engine():
    report = _canonical_prediction_report(
        _dataset(),
        forecast_horizon=6,
        rolling_horizons=(1, 6, 24),
        max_rolling_folds=4,
    )

    assert report["engine"] == "canonical PredictionEngine via forecast_site_signals"
    assert report["source_data_sha256"] == "a" * 64
    assert len(report["canonical_bundle_history_sha256"]) == 64
    assert report["holdout_window"] == {
        "method": "single_final_chronological_holdout",
        "training_samples": 114,
        "training_start_utc": _dataset().timestamps[0].isoformat(),
        "training_end_utc": _dataset().timestamps[113].isoformat(),
        "holdout_samples": 6,
        "holdout_start_utc": _dataset().timestamps[114].isoformat(),
        "holdout_end_utc": _dataset().timestamps[119].isoformat(),
        "excluded_from_candidate_selection": True,
        "excluded_from_rolling_origin_evaluation": True,
        "excluded_from_interval_calibration": True,
    }
    assert set(report["signals"]) == {"load", "solar", "wind", "price"}
    for signal in report["signals"].values():
        assert signal["data_provenance"] == "public_historical"
        assert signal["selected_model"]
        assert len(signal["input_history_sha256"]) == 64
        selection = signal["selection_backtest"]
        assert selection["horizon_hours"] == 6
        assert selection["max_backtest_folds"] == 4
        assert selection["fold_indices"] == [
            fold["fold_index"] for fold in selection["fold_metrics"]
        ]
        matching_horizon = signal["rolling_origin_candidate_evaluations"]["6"]
        selected_rolling = next(
            model for model in matching_horizon["models"]
            if model["model_id"] == signal["selected_model"]
        )
        rolling_folds = {
            fold["fold_index"]: fold for fold in selected_rolling["fold_metrics"]
        }
        assert set(selection["fold_indices"]).issubset(rolling_folds)
        assert set(selection["fold_indices"]).isdisjoint(
            signal["interval_calibration_fold_indices"]
        )
        assert set(selection["fold_indices"]) | set(
            signal["interval_calibration_fold_indices"]
        ) == set(rolling_folds)
        for fold in selection["fold_metrics"]:
            rolling_fold = rolling_folds[fold["fold_index"]]
            assert fold["train_samples"] == rolling_fold["train_samples"]
            assert fold["samples"] == rolling_fold["samples"]
            assert fold["mae"] == pytest.approx(rolling_fold["mae"])
            assert fold["rmse"] == pytest.approx(rolling_fold["rmse"])
            assert fold["bias_predicted_minus_actual"] == pytest.approx(
                rolling_fold["bias_predicted_minus_actual"]
            )
        selection_folds = selection["fold_metrics"]
        total_selection_samples = sum(
            fold["samples"] for fold in selection_folds
        )
        assert selection["mae"] == pytest.approx(
            sum(fold["mae"] * fold["samples"] for fold in selection_folds)
            / total_selection_samples
        )
        assert selection["rmse"] == pytest.approx(
            math.sqrt(
                sum(
                    (fold["rmse"] ** 2) * fold["samples"]
                    for fold in selection_folds
                ) / total_selection_samples
            )
        )
        assert selection["bias_predicted_minus_actual"] == pytest.approx(
            sum(
                fold["bias_predicted_minus_actual"] * fold["samples"]
                for fold in selection_folds
            ) / total_selection_samples
        )
        assert signal["holdout_metrics"]["samples"] == 6
        assert signal["holdout_metrics"]["mae"] >= 0
        interval_diagnostics = signal["holdout_interval_diagnostics"]
        assert interval_diagnostics["samples"] == 6
        assert interval_diagnostics["nominal_coverage_percent"] == 90.0
        assert sum(
            bucket["samples"] for bucket in interval_diagnostics["lead_time_buckets"]
        ) == 6
        assert len(signal["forecast_points"]) == 6

        holdout_comparison = signal["holdout_candidate_evaluations"]
        assert "actual holdout values are used only for scoring" in holdout_comparison["method"]
        candidate_models = {
            item["model_id"]: item for item in holdout_comparison["models"]
        }
        assert set(candidate_models) == {
            "persistence", "seasonal_naive", "recent_mean", "linear_trend",
            "ridge_autoregressive_lag_only",
        }
        selected = candidate_models[signal["selected_model"]]
        assert selected["selected_for_forecast"] is True
        assert selected["metrics"] == signal["holdout_metrics"]
        assert all(
            len(item["forecast_points"]) == 6
            for item in candidate_models.values()
        )
        assert set(signal["rolling_origin_candidate_evaluations"]) == {"1", "6", "24"}
        for horizon_result in signal["rolling_origin_candidate_evaluations"].values():
            assert horizon_result["models"]
            assert horizon_result["best_by_mae"] in {
                item["model_id"] for item in horizon_result["models"]
            }
            evaluated_ids = {item["model_id"] for item in horizon_result["models"]}
            excluded_ids = {
                item["model_id"] for item in horizon_result["excluded_candidates"]
            }
            assert evaluated_ids.isdisjoint(excluded_ids)
            assert evaluated_ids | excluded_ids == {
                "persistence",
                "seasonal_naive",
                "recent_mean",
                "linear_trend",
                "ridge_autoregressive_lag_only",
            }
            assert all(item["reason"] for item in horizon_result["excluded_candidates"])
            for model in horizon_result["models"]:
                assert "bias_predicted_minus_actual" in model
                assert model["fold_metrics"]
                assert all(
                    fold["train_samples"] > 0 and fold["samples"] > 0
                    for fold in model["fold_metrics"]
                )

    timestamps = _dataset().timestamps
    horizon_24 = report["signals"]["load"]["rolling_origin_candidate_evaluations"]["24"]
    window = horizon_24["evaluation_window"]
    assert window["initial_history_start_utc"] == timestamps[0].isoformat()
    assert window["initial_history_end_utc"] == timestamps[47].isoformat()
    assert window["first_validation_start_utc"] == timestamps[48].isoformat()
    assert window["last_scored_validation_end_utc"] == timestamps[95].isoformat()
    assert window["complete_folds"] == 2
    assert window["scored_samples"] == 48
    assert window["excluded_trailing_samples"] == 18
    first_fold = horizon_24["models"][0]["fold_metrics"][0]
    assert first_fold["train_start_utc"] == timestamps[0].isoformat()
    assert first_fold["train_end_utc"] == timestamps[47].isoformat()
    assert first_fold["validation_start_utc"] == timestamps[48].isoformat()
    assert first_fold["validation_end_utc"] == timestamps[71].isoformat()


def test_final_holdout_values_cannot_change_model_selection_or_forecast():
    original = _dataset()
    changed = _dataset()
    changed.history["load"] = (
        changed.history["load"][:-6]
        + tuple(value + 100.0 for value in changed.history["load"][-6:])
    )

    original_report = _canonical_prediction_report(original, 6, rolling_horizons=(1, 24))
    changed_report = _canonical_prediction_report(changed, 6, rolling_horizons=(1, 24))
    original_load = original_report["signals"]["load"]
    changed_load = changed_report["signals"]["load"]

    assert changed_load["selected_model"] == original_load["selected_model"]
    assert changed_load["selection_backtest"] == original_load["selection_backtest"]
    assert (
        changed_load["rolling_origin_candidate_evaluations"]
        == original_load["rolling_origin_candidate_evaluations"]
    )
    assert changed_load["forecast_points"] == original_load["forecast_points"]
    assert (
        changed_load["holdout_interval_diagnostics"]
        != original_load["holdout_interval_diagnostics"]
    )
    assert changed_load["holdout_metrics"] != original_load["holdout_metrics"]

    original_candidates = {
        item["model_id"]: item
        for item in original_load["holdout_candidate_evaluations"]["models"]
    }
    changed_candidates = {
        item["model_id"]: item
        for item in changed_load["holdout_candidate_evaluations"]["models"]
    }
    assert set(original_candidates) == set(changed_candidates)
    for model_id in original_candidates:
        # Changing only holdout actuals cannot change any candidate forecast.
        assert (
            original_candidates[model_id]["forecast_points"]
            == changed_candidates[model_id]["forecast_points"]
        )
        # The same unchanged forecasts are rescored against the changed actuals.
        assert original_candidates[model_id]["metrics"] != changed_candidates[model_id]["metrics"]


def test_canonical_report_requires_minimum_training_history_before_holdout():
    with pytest.raises(ValueError, match="at least 78 contiguous hourly observations"):
        _canonical_prediction_report(_dataset(count=77), forecast_horizon=6)


def test_canonical_rolling_report_accounts_for_incomplete_trailing_block():
    dataset = _dataset(count=125)
    report = _canonical_prediction_report(
        dataset,
        forecast_horizon=6,
        rolling_horizons=(24,),
    )

    evaluation = report["signals"]["load"]["rolling_origin_candidate_evaluations"]["24"]
    window = evaluation["evaluation_window"]

    assert window == {
        "initial_history_samples": 48,
        "initial_history_start_utc": dataset.timestamps[0].isoformat(),
        "initial_history_end_utc": dataset.timestamps[47].isoformat(),
        "first_validation_start_utc": dataset.timestamps[48].isoformat(),
        "last_scored_validation_end_utc": dataset.timestamps[95].isoformat(),
        "validation_horizon_hours": 24,
        "complete_folds": 2,
        "available_complete_folds": 2,
        "evaluated_folds": 2,
        "skipped_complete_folds": 0,
        "skipped_validation_samples": 0,
        "fold_indices": [1, 2],
        "max_rolling_folds": None,
        "selection_method": "all_complete_folds",
        "scored_samples": 48,
        "excluded_trailing_samples": 23,
    }
    assert all(len(model["fold_metrics"]) == 2 for model in evaluation["models"])
    assert "incomplete trailing observations are excluded" in report["rolling_evaluation_scope"].lower()


def test_canonical_rolling_report_samples_folds_evenly_and_reports_skips():
    dataset = _dataset(count=125)
    report = _canonical_prediction_report(
        dataset,
        forecast_horizon=6,
        rolling_horizons=(1, 6),
        max_rolling_folds=4,
    )

    evaluation = report["signals"]["load"]["rolling_origin_candidate_evaluations"]["1"]
    window = evaluation["evaluation_window"]

    assert window["available_complete_folds"] == 71
    assert window["evaluated_folds"] == 4
    assert window["skipped_complete_folds"] == 67
    assert window["skipped_validation_samples"] == 67
    assert window["fold_indices"] == [1, 24, 47, 71]
    assert window["first_validation_start_utc"] == dataset.timestamps[48].isoformat()
    assert window["last_scored_validation_end_utc"] == dataset.timestamps[118].isoformat()
    assert window["scored_samples"] == 4
    assert window["excluded_trailing_samples"] == 0
    assert window["selection_method"] == (
        "deterministic_even_spacing_with_first_and_last_fold"
    )
    for model in evaluation["models"]:
        assert [fold["fold_index"] for fold in model["fold_metrics"]] == [1, 24, 47, 71]


def test_canonical_rolling_report_rejects_one_fold_cap_when_sampling_is_required():
    with pytest.raises(ValueError, match="at least 2"):
        _canonical_prediction_report(
            _dataset(count=125),
            forecast_horizon=6,
            rolling_horizons=(1,),
            max_rolling_folds=1,
        )




def test_canonical_report_requires_one_complete_selection_fold_at_long_horizons():
    with pytest.raises(ValueError, match="at least 384 contiguous hourly observations"):
        _canonical_prediction_report(_dataset(count=383), forecast_horizon=168)


def test_seasonal_holdout_selection_returns_disjoint_windows_and_excludes_final_holdout():
    dataset = _dataset(count=24 * 365)
    windows = _seasonal_holdout_windows(
        dataset.timestamps,
        168,
        minimum_training_samples=216,
        final_holdout_samples=168,
    )

    assert [item["season"] for item in windows] == [
        "winter_2020", "spring_2020", "summer_2020", "autumn_2020",
    ]
    final_holdout_start = len(dataset.timestamps) - 168
    previous_end = None
    for item in windows:
        assert item["start_index"] >= 216
        assert item["end_index"] - item["start_index"] == 168
        assert item["end_index"] <= final_holdout_start
        if previous_end is not None:
            assert item["start_index"] >= previous_end
        previous_end = item["end_index"]




def test_training_prefix_digest_excludes_seasonal_holdout_actuals():
    original = _dataset(count=24 * 200)
    changed = _dataset(count=24 * 200)
    window = _seasonal_holdout_windows(
        original.timestamps,
        24,
        minimum_training_samples=72,
        final_holdout_samples=24,
    )[0]
    start_index = window["start_index"]
    end_index = window["end_index"]
    changed.history["load"] = (
        changed.history["load"][:start_index]
        + tuple(value + 100.0 for value in changed.history["load"][start_index:end_index])
        + changed.history["load"][end_index:]
    )

    original_training = _prefix_opsd_dataset(original, start_index)
    changed_training = _prefix_opsd_dataset(changed, start_index)
    original_through_holdout = _prefix_opsd_dataset(original, end_index)
    changed_through_holdout = _prefix_opsd_dataset(changed, end_index)

    assert original_training.data_sha256 == changed_training.data_sha256
    assert original_through_holdout.data_sha256 != changed_through_holdout.data_sha256

def test_seasonal_holdout_report_uses_only_pre_window_history_and_scores_all_candidates():
    dataset = _dataset(count=24 * 200)
    report = _canonical_seasonal_holdout_report(
        dataset,
        forecast_horizon=24,
        max_rolling_folds=2,
    )

    assert report["method"] == "walk_forward_last_complete_block_per_meteorological_season"
    assert report["horizon_hours"] == 24
    assert report["minimum_training_samples"] == 72
    assert report["max_rolling_folds"] == 2
    assert report["final_holdout_excluded"] is True
    assert [item["season"] for item in report["windows"]] == [
        "winter_2020", "spring_2020",
    ]

    final_holdout_start = dataset.timestamps[-24]
    for window in report["windows"]:
        start = datetime.fromisoformat(window["window_start_utc"])
        end = datetime.fromisoformat(window["window_end_utc_exclusive"])
        assert end - start == timedelta(hours=24)
        assert end <= final_holdout_start
        assert window["training_samples"] >= report["minimum_training_samples"]
        assert len(window["training_prefix_sha256"]) == 64
        assert set(window["signals"]) == {"load", "solar", "wind", "price"}

        for signal in window["signals"].values():
            assert signal["data_provenance"] == "public_historical"
            assert signal["selection_backtest"]["horizon_hours"] == 24
            assert signal["selection_backtest"]["folds"] <= 2
            assert signal["holdout_metrics"]["samples"] == 24
            assert signal["holdout_interval_diagnostics"]["samples"] == 24
            assert signal["holdout_interval_diagnostics"]["nominal_coverage_percent"] == 90.0
            assert signal["interval_calibration_mode"] == "shared_selection"
            assert signal["interval_selection_fold_indices"] == signal["interval_calibration_fold_indices"]
            assert signal["interval_calibration_samples"] >= len(signal["interval_calibration_fold_indices"])
            selected = [
                item for item in signal["candidate_models"]
                if item["model_id"] == signal["selected_model"]
            ]
            assert len(selected) == 1
            assert selected[0]["selected_for_forecast"] is True
            assert selected[0]["metrics"] == signal["holdout_metrics"]
            assert all(item["metrics"]["samples"] == 24 for item in signal["candidate_models"])
            candidate_ids = {item["model_id"] for item in signal["candidate_models"]}
            excluded_ids = set(signal["excluded_candidates"])
            assert candidate_ids.isdisjoint(excluded_ids)
            assert candidate_ids | excluded_ids == {
                "persistence",
                "seasonal_naive",
                "recent_mean",
                "linear_trend",
                "ridge_autoregressive_lag_only",
            }
            assert all(
                isinstance(reason, str) and reason
                for reason in signal["excluded_candidates"].values()
            )

def test_opsd_cli_exposes_a_bounded_rolling_fold_default_and_override():
    parser = build_parser()
    defaults = parser.parse_args(["--csv", "history.csv"])
    configured = parser.parse_args([
        "--csv", "history.csv",
        "--rolling-validation",
        "--max-rolling-folds", "24",
    ])

    assert defaults.max_rolling_folds == 168
    assert defaults.seasonal_holdout_windows is False
    assert defaults.max_seasonal_holdout_folds == 12
    assert configured.max_rolling_folds == 24

    seasonal = parser.parse_args([
        "--csv", "history.csv",
        "--seasonal-holdout-windows",
        "--max-seasonal-holdout-folds", "8",
    ])
    assert seasonal.seasonal_holdout_windows is True
    assert seasonal.max_seasonal_holdout_folds == 8

