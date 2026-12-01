from datetime import datetime, timedelta, timezone

import pytest

from islandos_core.canonical_runtime import CanonicalForecastRuntime, to_planning_forecast
from islandos_core.forecast_service import ForecastBundleRequest, ForecastService
from islandos_core.prediction_engine import ForecastRequest, PredictionEngine, SignalObservation


def _request(
    signal_id: str, unit: str, offset: float = 0.0, *,
    data_provenance: str = "unspecified",
    history_count: int = 96,
):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    history = tuple(
        SignalObservation(start + timedelta(hours=i), float(i % 24) + offset)
        for i in range(history_count)
    )
    targets = tuple(start + timedelta(hours=history_count + i) for i in range(6))
    return ForecastRequest(
        signal_id, unit, history, targets,
        data_provenance=data_provenance,
    )


def _disjoint_runtime():
    return CanonicalForecastRuntime(
        service=ForecastService(
            engine=PredictionEngine(separate_interval_calibration=True)
        )
    )


def test_canonical_runtime_returns_immutable_aligned_planning_arrays():
    request = ForecastBundleRequest((
        _request("load", "kW", data_provenance="measured_site"),
        _request("solar", "kW", 2.0, data_provenance="public_historical"),
    ))
    result = CanonicalForecastRuntime().prepare(
        request, required_units={"load": "kW", "solar": "kW"},
        initial_history=72, backtest_horizon=12,
    )
    assert len(result.timestamps) == 6
    assert set(result.values) == {"load", "solar"}
    assert result.units["load"] == "kW"
    assert result.data_provenance == {
        "load": "measured_site",
        "solar": "public_historical",
    }
    assert len(result.history_digests["solar"]) == 64
    assert result.quality["load"].interval_calibration_mode == "shared_selection"
    assert (
        result.quality["load"].selection_fold_indices
        == result.quality["load"].calibration_fold_indices
    )
    with pytest.raises(TypeError):
        result.data_provenance["load"] = "synthetic_demo"
    with pytest.raises(TypeError):
        result.values["load"] = (1.0,)
    with pytest.raises(TypeError):
        result.quality["load"] = result.quality["solar"]


def test_canonical_runtime_preserves_disjoint_forecast_quality_for_planners():
    request = ForecastBundleRequest((
        _request("load", "kW", history_count=168),
        _request("solar", "kW", 2.0, history_count=168),
    ))
    result = _disjoint_runtime().prepare(
        request,
        required_units={"load": "kW", "solar": "kW"},
        initial_history=72,
        backtest_horizon=12,
    )

    for signal_id in ("load", "solar"):
        quality = result.quality[signal_id]
        assert quality.interval_calibration_mode == "disjoint_rolling_folds"
        assert len(quality.selection_fold_indices) == 6
        assert len(quality.calibration_fold_indices) == 2
        assert set(quality.selection_fold_indices).isdisjoint(
            quality.calibration_fold_indices
        )
        assert quality.validation_metrics.folds == 6
        assert quality.validation_metrics.samples == 72
        assert quality.interval_calibration_samples == 24


def test_canonical_planning_contract_rejects_overlapping_calibration_folds():
    request = ForecastBundleRequest((_request("load", "kW", history_count=168),))
    result = _disjoint_runtime()._service.forecast_bundle(
        request, initial_history=72, backtest_horizon=12
    )
    forecast = result.forecasts["load"]
    object.__setattr__(
        forecast,
        "interval_calibration_fold_indices",
        forecast.interval_selection_fold_indices,
    )

    with pytest.raises(ValueError, match="must be disjoint"):
        to_planning_forecast(result, required_units={"load": "kW"})


def test_canonical_runtime_rejects_missing_required_signal_before_forecasting():
    request = ForecastBundleRequest((_request("load", "kW"),))
    with pytest.raises(ValueError, match="missing"):
        CanonicalForecastRuntime().prepare(
            request, required_units={"load": "kW", "solar": "kW"}
        )


def test_canonical_runtime_rejects_unit_mismatch():
    request = ForecastBundleRequest((_request("load", "MW"),))
    with pytest.raises(ValueError, match="units"):
        CanonicalForecastRuntime().prepare(
            request, required_units={"load": "kW"}
        )


def test_canonical_planning_contract_rejects_non_hourly_target_grid():
    request = ForecastBundleRequest((_request("load", "kW"),))
    result = CanonicalForecastRuntime()._service.forecast_bundle(
        request, initial_history=72, backtest_horizon=12
    )
    start = result.target_timestamps[0]
    object.__setattr__(
        result,
        "target_timestamps",
        tuple(start + timedelta(hours=2 * index) for index in range(6)),
    )

    with pytest.raises(ValueError, match="contiguous hourly"):
        to_planning_forecast(result, required_units={"load": "kW"})


def test_canonical_planning_contract_rejects_naive_target_timestamp_before_normalizing():
    request = ForecastBundleRequest((_request("load", "kW"),))
    result = CanonicalForecastRuntime()._service.forecast_bundle(
        request, initial_history=72, backtest_horizon=12
    )
    timestamps = list(result.target_timestamps)
    timestamps[0] = timestamps[0].replace(tzinfo=None)
    object.__setattr__(result, "target_timestamps", tuple(timestamps))

    with pytest.raises(ValueError, match="timezone-aware"):
        to_planning_forecast(result, required_units={"load": "kW"})


def test_canonical_planning_contract_rejects_invalid_digest():
    request = ForecastBundleRequest((_request("load", "kW"),))
    result = CanonicalForecastRuntime()._service.forecast_bundle(
        request, initial_history=72, backtest_horizon=12
    )
    object.__setattr__(result, "bundle_sha256", "not-a-digest")
    with pytest.raises(ValueError, match="SHA-256"):
        to_planning_forecast(result, required_units={"load": "kW"})
