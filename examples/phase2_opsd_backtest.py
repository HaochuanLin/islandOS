"""Run the generic IslandOS forecast engine on a local OPSD hourly CSV.

Example:
    python examples/phase2_opsd_backtest.py --csv ./time_series_60min_singleindex.csv --region AT
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Sequence

from islandos_core.forecast_engine import evaluate_signal_rolling, forecast_signals
from islandos_core.forecast_signal_catalog import FORECAST_SIGNAL_SPECS, forecast_site_signals
from islandos_core.opsd_adapter import load_opsd_singleindex_csv
from islandos_core.prediction_engine import ForecastRequest, PredictionEngine, SignalObservation


def _utc_bound(raw: str | None) -> datetime | None:
    if raw is None:
        return None
    value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if value.tzinfo is None or value.utcoffset() is None:
        raise argparse.ArgumentTypeError("date bounds must include a UTC offset, e.g. 2020-01-01T00:00:00Z")
    return value


_OPSD_CANONICAL_SIGNAL_MAP = {
    # OPSD source units are retained by the loader. These explicit scale factors
    # adapt them to IslandOS canonical units without silently changing the source.
    "load": ("load_kw", "MW", "kW", 1000.0, "MW × 1000 = kW"),
    "solar": ("pv_power_kw", "MW", "kW", 1000.0, "MW × 1000 = kW"),
    "wind": ("wind_power_kw", "MW", "kW", 1000.0, "MW × 1000 = kW"),
    "price": ("tariff_per_kwh", "EUR/MWh", "EUR/kWh", 0.001, "EUR/MWh × 0.001 = EUR/kWh"),
}


def _canonicalize_opsd_history(dataset):
    """Convert OPSD fields to canonical IslandOS IDs with explicit unit scaling."""
    canonical_history = {}
    canonical_units = {}
    source_mapping = {}
    for source_signal, values in dataset.history.items():
        if source_signal not in _OPSD_CANONICAL_SIGNAL_MAP:
            raise ValueError(f"unsupported OPSD signal for canonical forecasting: {source_signal}")
        signal_id, expected_source_unit, forecast_unit, factor, expression = _OPSD_CANONICAL_SIGNAL_MAP[source_signal]
        actual_source_unit = dataset.units.get(source_signal)
        if actual_source_unit != expected_source_unit:
            raise ValueError(
                f"{source_signal} source unit mismatch: expected {expected_source_unit}, got {actual_source_unit}"
            )
        canonical_history[signal_id] = tuple(float(value) * factor for value in values)
        canonical_units[signal_id] = forecast_unit
        source_mapping[source_signal] = {
            "canonical_signal_id": signal_id,
            "source_unit": expected_source_unit,
            "forecast_unit": forecast_unit,
            "multiplier": factor,
            "conversion": expression,
        }
    if not canonical_history:
        raise ValueError("OPSD dataset contains no signals for canonical forecasting")
    return canonical_history, canonical_units, source_mapping


def _score_holdout(actual, predicted):
    """Score one untouched chronological holdout in the signal's canonical unit."""
    actual_values = tuple(float(value) for value in actual)
    predicted_values = tuple(float(value) for value in predicted)
    if not actual_values or len(actual_values) != len(predicted_values):
        raise ValueError("holdout actual and predicted values must have equal non-empty lengths")
    if any(not math.isfinite(value) for value in actual_values + predicted_values):
        raise ValueError("holdout actual and predicted values must be finite")
    errors = tuple(guess - truth for truth, guess in zip(actual_values, predicted_values))
    denominator = sum(abs(value) for value in actual_values)
    return {
        "samples": len(actual_values),
        "mae": sum(abs(error) for error in errors) / len(errors),
        "rmse": math.sqrt(sum(error * error for error in errors) / len(errors)),
        "bias_predicted_minus_actual": sum(errors) / len(errors),
        "wape_percent": (
            None
            if denominator == 0
            else sum(abs(error) for error in errors) / denominator * 100.0
        ),
    }


def _score_interval_coverage(actual, forecast_points, *, nominal_coverage: float):
    """Measure precomputed forecast-band coverage on an untouched holdout.

    This is an evaluation diagnostic only. Holdout actuals are never used to
    select the model or construct the forecast bounds.
    """
    actual_values = tuple(float(value) for value in actual)
    points = tuple(forecast_points)
    if not actual_values or len(actual_values) != len(points):
        raise ValueError("interval actuals and forecast points must have equal non-empty lengths")
    if isinstance(nominal_coverage, bool) or not math.isfinite(float(nominal_coverage)):
        raise ValueError("nominal_coverage must be a finite number between zero and one")
    nominal = float(nominal_coverage)
    if not 0.0 < nominal < 1.0:
        raise ValueError("nominal_coverage must be between zero and one")
    if any(not math.isfinite(value) for value in actual_values):
        raise ValueError("interval actuals must be finite")

    lower_bounds = []
    upper_bounds = []
    interval_widths = []
    for index, point in enumerate(points):
        try:
            lower = float(point.lower_bound)
            predicted = float(point.predicted_value)
            upper = float(point.upper_bound)
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError(f"forecast point {index} must expose numeric interval bounds") from exc
        if not all(math.isfinite(value) for value in (lower, predicted, upper)):
            raise ValueError(f"forecast point {index} bounds and prediction must be finite")
        if lower > predicted or predicted > upper:
            raise ValueError(f"forecast point {index} bounds must contain its prediction")
        width = upper - lower
        if not math.isfinite(width) or width < 0.0:
            raise ValueError(f"forecast point {index} interval width must be finite and non-negative")
        lower_bounds.append(lower)
        upper_bounds.append(upper)
        interval_widths.append(width)

    below_lower = [
        truth < lower for truth, lower in zip(actual_values, lower_bounds)
    ]
    above_upper = [
        truth > upper for truth, upper in zip(actual_values, upper_bounds)
    ]
    covered = [
        not below and not above
        for below, above in zip(below_lower, above_upper)
    ]
    sample_count = len(actual_values)
    covered_count = sum(covered)
    coverage_percent = covered_count / sample_count * 100.0

    # The Winkler-style score combines interval width with a penalty for
    # observations outside the precomputed bounds. It is a descriptive
    # sharpness/coverage diagnostic, not a claim of probabilistic calibration.
    interval_score_penalty = 2.0 / (1.0 - nominal)
    interval_scores = []
    for truth, lower, upper, width in zip(
        actual_values, lower_bounds, upper_bounds, interval_widths
    ):
        if truth < lower:
            miss_distance = lower - truth
        elif truth > upper:
            miss_distance = truth - upper
        else:
            miss_distance = 0.0
        score = width + interval_score_penalty * miss_distance
        if not math.isfinite(score):
            raise ValueError("interval score must be finite")
        interval_scores.append(score)

    # Keep lead-time diagnostics useful for both short and 168-hour horizons.
    # Empty buckets are omitted; the final bucket ends at the requested horizon.
    bucket_reports = []
    bucket_start = 1
    for bucket_end in (24, 72, sample_count):
        end = min(bucket_end, sample_count)
        if bucket_start > end:
            continue
        start_index = bucket_start - 1
        end_index = end
        bucket_covered = sum(covered[start_index:end_index])
        bucket_samples = end_index - start_index
        bucket_reports.append({
            "lead_start_hour": bucket_start,
            "lead_end_hour": end,
            "samples": bucket_samples,
            "covered_samples": bucket_covered,
            "coverage_percent": bucket_covered / bucket_samples * 100.0,
            "below_lower_bound_count": sum(below_lower[start_index:end_index]),
            "above_upper_bound_count": sum(above_upper[start_index:end_index]),
            "mean_interval_width": sum(
                interval_widths[start_index:end_index]
            ) / bucket_samples,
            "mean_interval_score": sum(
                interval_scores[start_index:end_index]
            ) / bucket_samples,
        })
        bucket_start = end + 1

    return {
        "method": "empirical_coverage_of_precomputed_bounds_on_untouched_holdout",
        "interval_score_method": "winkler_style_central_interval_score; descriptive_only",
        "holdout_actuals_used_for_model_selection": False,
        "holdout_actuals_used_for_interval_construction": False,
        "nominal_coverage_level": nominal,
        "nominal_coverage_percent": nominal * 100.0,
        "samples": sample_count,
        "covered_samples": covered_count,
        "coverage_percent": coverage_percent,
        "coverage_gap_percentage_points": coverage_percent - nominal * 100.0,
        "below_lower_bound_count": sum(below_lower),
        "above_upper_bound_count": sum(above_upper),
        "mean_interval_width": sum(interval_widths) / sample_count,
        "mean_interval_score": sum(interval_scores) / sample_count,
        "lead_time_buckets": bucket_reports,
    }


def _canonical_prediction_report(
    dataset,
    forecast_horizon: int,
    rolling_horizons=(),
    max_rolling_folds: int | None = None,
):
    """Evaluate model selection on history and score it on an untouched final block."""
    if (
        isinstance(forecast_horizon, bool)
        or not isinstance(forecast_horizon, int)
        or not 1 <= forecast_horizon <= 168
    ):
        raise ValueError("forecast_horizon must be an integer from 1 to 168 hours")

    timestamps = tuple(dataset.timestamps)
    # Candidate selection needs at least one complete rolling block after
    # its 48-observation initial prefix. Keep the 72-sample domain minimum too.
    minimum_training_samples = max(72, 48 + forecast_horizon)
    if len(timestamps) < minimum_training_samples + forecast_horizon:
        required = minimum_training_samples + forecast_horizon
        raise ValueError(
            f"OPSD history requires at least {required} contiguous hourly observations: "
            f"{minimum_training_samples} for canonical model selection and "
            f"{forecast_horizon} for the untouched final chronological holdout"
        )

    canonical_history, canonical_units, source_mapping = _canonicalize_opsd_history(dataset)
    training_timestamps = tuple(
        stamp.astimezone(timezone.utc) for stamp in timestamps[:-forecast_horizon]
    )
    holdout_timestamps = tuple(
        stamp.astimezone(timezone.utc) for stamp in timestamps[-forecast_horizon:]
    )
    training_history = {
        signal_id: tuple(values[:-forecast_horizon])
        for signal_id, values in canonical_history.items()
    }
    holdout_history = {
        signal_id: tuple(values[-forecast_horizon:])
        for signal_id, values in canonical_history.items()
    }

    engine = PredictionEngine(
        include_ridge_candidate=True,
        separate_interval_calibration=True,
    )
    bundle = forecast_site_signals(
        training_timestamps,
        training_history,
        canonical_units,
        forecast_horizon,
        data_provenance={
            signal_id: "public_historical" for signal_id in canonical_history
        },
        engine=engine,
        backtest_horizon=forecast_horizon,
        season_length=24,
        max_backtest_folds=max_rolling_folds,
    )
    initial_history = min(48, len(training_timestamps) - 1)
    signals = {}
    for source_signal, mapping in source_mapping.items():
        signal_id = mapping["canonical_signal_id"]
        spec = FORECAST_SIGNAL_SPECS[signal_id]
        candidate_evaluations = {}
        for validation_horizon in rolling_horizons:
            evaluation = engine.evaluate_candidates_detailed(
                training_history[signal_id],
                initial_history=initial_history,
                horizon=validation_horizon,
                season_length=24,
                non_negative=spec.non_negative,
                max_folds=max_rolling_folds,
            )
            ranking = evaluation.ranked_candidates
            available_complete_folds = (
                len(training_history[signal_id]) - initial_history
            ) // validation_horizon
            selected_fold_indices = [
                fold.fold_index for fold in ranking[0].fold_metrics
            ]
            if not selected_fold_indices:
                raise RuntimeError("canonical rolling evaluation returned no complete folds")
            scored_samples = ranking[0].samples
            skipped_complete_folds = (
                available_complete_folds - len(selected_fold_indices)
            )
            skipped_validation_samples = skipped_complete_folds * validation_horizon
            excluded_trailing_samples = (
                len(training_history[signal_id]) - initial_history
            ) % validation_horizon
            first_validation_index = (
                initial_history + (selected_fold_indices[0] - 1) * validation_horizon
            )
            last_validation_end_index = (
                initial_history + selected_fold_indices[-1] * validation_horizon - 1
            )
            candidate_evaluations[str(validation_horizon)] = {
                "evaluation_window": {
                    "initial_history_samples": initial_history,
                    "initial_history_start_utc": training_timestamps[0].isoformat(),
                    "initial_history_end_utc": training_timestamps[initial_history - 1].isoformat(),
                    "first_validation_start_utc": training_timestamps[first_validation_index].isoformat(),
                    "last_scored_validation_end_utc": training_timestamps[
                        last_validation_end_index
                    ].isoformat(),
                    "validation_horizon_hours": validation_horizon,
                    "complete_folds": available_complete_folds,
                    "available_complete_folds": available_complete_folds,
                    "evaluated_folds": len(selected_fold_indices),
                    "skipped_complete_folds": skipped_complete_folds,
                    "skipped_validation_samples": skipped_validation_samples,
                    "fold_indices": selected_fold_indices,
                    "max_rolling_folds": max_rolling_folds,
                    "selection_method": (
                        "all_complete_folds"
                        if not skipped_complete_folds
                        else "deterministic_even_spacing_with_first_and_last_fold"
                    ),
                    "scored_samples": scored_samples,
                    "excluded_trailing_samples": excluded_trailing_samples,
                },
                "best_by_mae": ranking[0].model_id,
                "excluded_candidates": [
                    {"model_id": item.model_id, "reason": item.reason}
                    for item in evaluation.excluded_candidates
                ],
                "models": [
                    {
                        "model_id": item.model_id,
                        "model_version": item.model_version,
                        "folds": item.folds,
                        "samples": item.samples,
                        "mae": item.mae,
                        "rmse": item.rmse,
                        "bias_predicted_minus_actual": item.bias_predicted_minus_actual,
                        "wape_percent": item.wape_percent,
                        "fold_metrics": [
                            {
                                "fold_index": fold.fold_index,
                                "train_start_utc": training_timestamps[0].isoformat(),
                                "train_end_utc": training_timestamps[
                                    initial_history + (fold.fold_index - 1) * validation_horizon - 1
                                ].isoformat(),
                                "validation_start_utc": training_timestamps[
                                    initial_history + (fold.fold_index - 1) * validation_horizon
                                ].isoformat(),
                                "validation_end_utc": training_timestamps[
                                    initial_history + fold.fold_index * validation_horizon - 1
                                ].isoformat(),
                                "train_samples": fold.train_samples,
                                "samples": fold.samples,
                                "mae": fold.mae,
                                "rmse": fold.rmse,
                                "bias_predicted_minus_actual": fold.bias_predicted_minus_actual,
                            }
                            for fold in item.fold_metrics
                        ],
                    }
                    for item in ranking
                ],
            }

        result = bundle.results[signal_id]
        predicted_holdout = tuple(point.predicted_value for point in result.points)
        if tuple(point.timestamp for point in result.points) != holdout_timestamps:
            raise RuntimeError("canonical forecast targets do not match the final chronological holdout")
        interval_diagnostics = _score_interval_coverage(
            holdout_history[signal_id],
            result.points,
            nominal_coverage=result.confidence_level,
        )

        # Generate every candidate forecast from the same pre-holdout history.
        # Actual holdout values are passed only to the scoring function below.
        holdout_request = ForecastRequest(
            signal_id=signal_id,
            unit=canonical_units[signal_id],
            history=tuple(
                SignalObservation(timestamp=stamp, value=value)
                for stamp, value in zip(training_timestamps, training_history[signal_id])
            ),
            target_timestamps=holdout_timestamps,
            non_negative=spec.non_negative,
            data_provenance="public_historical",
        )
        holdout_candidate_models = []
        holdout_candidate_exclusions = {}
        selected_holdout_metrics = None
        for candidate_id, candidate_version in engine.available_candidates():
            try:
                candidate_predictions = engine.predict_candidate(
                    holdout_request,
                    candidate_id,
                    season_length=24,
                )
            except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
                holdout_candidate_exclusions[candidate_id] = f"{type(exc).__name__}: {exc}"
                continue

            candidate_metrics = _score_holdout(
                holdout_history[signal_id],
                candidate_predictions,
            )
            if candidate_id == result.model_id:
                if candidate_predictions != predicted_holdout:
                    raise RuntimeError(
                        "selected candidate forecast differs from canonical prediction service output"
                    )
                selected_holdout_metrics = candidate_metrics

            holdout_candidate_models.append({
                "model_id": candidate_id,
                "model_version": candidate_version,
                "selected_for_forecast": candidate_id == result.model_id,
                "metrics": candidate_metrics,
                "forecast_points": [
                    {
                        "timestamp_utc": stamp.isoformat(),
                        "predicted_value": prediction,
                    }
                    for stamp, prediction in zip(holdout_timestamps, candidate_predictions)
                ],
            })

        if selected_holdout_metrics is None:
            raise RuntimeError("selected canonical model did not produce a valid holdout forecast")

        signals[source_signal] = {
            "canonical_signal_id": signal_id,
            "input_history_sha256": result.input_history_sha256,
            "unit": result.unit,
            "data_provenance": result.data_provenance,
            "selected_model": result.model_id,
            "selected_model_version": result.model_version,
            "selection_backtest": {
                "horizon_hours": forecast_horizon,
                "max_backtest_folds": max_rolling_folds,
                "fold_indices": [
                    fold.fold_index for fold in result.backtest.fold_metrics
                ],
                "folds": result.backtest.folds,
                "samples": result.backtest.samples,
                "mae": result.backtest.mae,
                "rmse": result.backtest.rmse,
                "bias_predicted_minus_actual": result.backtest.bias_predicted_minus_actual,
                "wape_percent": result.backtest.wape_percent,
                "fold_metrics": [
                    {
                        "fold_index": fold.fold_index,
                        "train_samples": fold.train_samples,
                        "samples": fold.samples,
                        "mae": fold.mae,
                        "rmse": fold.rmse,
                        "bias_predicted_minus_actual": fold.bias_predicted_minus_actual,
                    }
                    for fold in result.backtest.fold_metrics
                ],
            },
            "holdout_metrics": selected_holdout_metrics,
            "holdout_interval_diagnostics": interval_diagnostics,
            "holdout_candidate_evaluations": {
                "method": (
                    "all registered candidates forecast from the same pre-holdout history; "
                    "actual holdout values are used only for scoring"
                ),
                "models": holdout_candidate_models,
                "excluded_candidates": holdout_candidate_exclusions,
            },
            "rolling_origin_candidate_evaluations": candidate_evaluations,
            "forecast_points": [
                {
                    "timestamp_utc": point.timestamp.isoformat(),
                    "predicted_value": point.predicted_value,
                    "lower_bound": point.lower_bound,
                    "upper_bound": point.upper_bound,
                }
                for point in result.points
            ],
            "interval_method": result.interval_method,
            "interval_calibration_mode": result.interval_calibration_mode,
            "interval_calibration_samples": result.interval_calibration_samples,
            "interval_selection_fold_indices": list(result.interval_selection_fold_indices),
            "interval_calibration_fold_indices": list(result.interval_calibration_fold_indices),
            "limitations": list(result.limitations),
        }
    return {
        "engine": "canonical PredictionEngine via forecast_site_signals",
        "source_data_sha256": dataset.data_sha256,
        "canonical_bundle_history_sha256": bundle.input_history_sha256,
        "source_to_canonical_mapping": source_mapping,
        "holdout_window": {
            "method": "single_final_chronological_holdout",
            "training_samples": len(training_timestamps),
            "training_start_utc": training_timestamps[0].isoformat(),
            "training_end_utc": training_timestamps[-1].isoformat(),
            "holdout_samples": forecast_horizon,
            "holdout_start_utc": holdout_timestamps[0].isoformat(),
            "holdout_end_utc": holdout_timestamps[-1].isoformat(),
            "excluded_from_candidate_selection": True,
            "excluded_from_rolling_origin_evaluation": True,
            "excluded_from_interval_calibration": True,
        },
        "candidate_selection": (
            "lowest aggregate MAE among registered candidates on pre-holdout chronological "
            "rolling-origin replay at the requested forecast horizon; not a deployment "
            "promotion gate"
        ),
        "rolling_evaluation_scope": (
            "Rolling-origin candidate evaluations use only the pre-holdout training history. "
            "Each requested horizon uses chronological expanding-window blocks and trains only "
            "on observations available before each block. When max_rolling_folds is set, complete "
            "folds are sampled deterministically and evenly with the first and last folds retained. "
            "Incomplete trailing observations are excluded rather than shortened into a different horizon."
        ),
        "signals": signals,
        "limitations": [
            "OPSD observations are geographically aggregated public history, not facility telemetry.",
            "Unit scaling is explicit and does not convert country-level values into site-level values.",
            "Candidate selection and empirical error-band estimation reuse pre-holdout rolling-origin history; "
            "intervals are descriptive and not independently calibrated.",
            "The final chronological holdout is one historical test block, not repeated independent "
            "validation across sites, seasons, or operating regimes.",
            "No site accuracy, operational feasibility, or customer savings are established.",
        ],
    }


def _meteorological_season_label(stamp: datetime) -> str:
    """Return a Northern Hemisphere meteorological season and its ending year."""
    if stamp.month in (12, 1, 2):
        season_year = stamp.year + (1 if stamp.month == 12 else 0)
        return f"winter_{season_year}"
    if stamp.month in (3, 4, 5):
        return f"spring_{stamp.year}"
    if stamp.month in (6, 7, 8):
        return f"summer_{stamp.year}"
    return f"autumn_{stamp.year}"


def _seasonal_holdout_windows(
    timestamps,
    horizon: int,
    *,
    minimum_training_samples: int,
    final_holdout_samples: int,
):
    """Select one complete final block per season, excluding the final holdout.

    Each selected block is scored using only observations before its start.
    Earlier seasonal blocks may become historical input for later windows,
    matching a walk-forward operating process rather than a shuffled split.
    """
    stamps = tuple(timestamps)
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon < 1:
        raise ValueError("horizon must be a positive integer")
    if (
        isinstance(minimum_training_samples, bool)
        or not isinstance(minimum_training_samples, int)
        or minimum_training_samples < 1
    ):
        raise ValueError("minimum_training_samples must be a positive integer")
    if (
        isinstance(final_holdout_samples, bool)
        or not isinstance(final_holdout_samples, int)
        or not 1 <= final_holdout_samples <= len(stamps)
    ):
        raise ValueError("final_holdout_samples must be an integer within the timestamp history")
    normalized = []
    for index, stamp in enumerate(stamps):
        if not isinstance(stamp, datetime) or stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError(f"timestamps[{index}] must be timezone-aware")
        normalized.append(stamp.astimezone(timezone.utc))
    if any(
        right - left != timedelta(hours=1)
        for left, right in zip(normalized, normalized[1:])
    ):
        raise ValueError("seasonal holdouts require contiguous hourly UTC timestamps")

    final_holdout_start = len(normalized) - final_holdout_samples
    grouped = {}
    for index, stamp in enumerate(normalized):
        grouped.setdefault(_meteorological_season_label(stamp), []).append(index)

    windows = []
    for season, indices in sorted(grouped.items(), key=lambda item: item[1][0]):
        if len(indices) < horizon:
            continue
        selected = indices[-horizon:]
        start_index = selected[0]
        end_index = selected[-1] + 1
        if selected != list(range(start_index, end_index)):
            continue
        if start_index < minimum_training_samples or end_index > final_holdout_start:
            continue
        windows.append({
            "season": season,
            "start_index": start_index,
            "end_index": end_index,
        })
    return windows


def _prefix_opsd_dataset(dataset, end_index: int):
    """Build a provenance-correct dataset prefix ending before/at one holdout."""
    timestamps = tuple(dataset.timestamps[:end_index])
    history = {
        signal: tuple(values[:end_index])
        for signal, values in dataset.history.items()
    }
    region_code = getattr(dataset, "region_code", "unknown")
    source_version = getattr(dataset, "source_version", "unknown")
    source_columns = dict(getattr(dataset, "source_columns", {}))
    units = dict(dataset.units)
    digest_payload = {
        "source_version": source_version,
        "region_code": region_code,
        "timestamps_utc": [
            stamp.astimezone(timezone.utc).isoformat() for stamp in timestamps
        ],
        "source_columns": source_columns,
        "units": units,
        "history": history,
    }
    canonical = json.dumps(
        digest_payload, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return SimpleNamespace(
        region_code=region_code,
        timestamps=timestamps,
        history=history,
        units=units,
        source_columns=source_columns,
        source_name=getattr(dataset, "source_name", "Open Power System Data"),
        source_version=source_version,
        source_url=getattr(dataset, "source_url", ""),
        attribution=getattr(dataset, "attribution", ""),
        data_sha256=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    )


def _canonical_seasonal_holdout_report(
    dataset,
    forecast_horizon: int,
    *,
    max_rolling_folds: int = 12,
):
    """Evaluate independent chronological holdouts near each season's end."""
    minimum_training_samples = max(72, 48 + forecast_horizon)
    windows = _seasonal_holdout_windows(
        dataset.timestamps,
        forecast_horizon,
        minimum_training_samples=minimum_training_samples,
        final_holdout_samples=forecast_horizon,
    )
    reports = []
    for window in windows:
        start_index = window["start_index"]
        end_index = window["end_index"]
        training_prefix = _prefix_opsd_dataset(dataset, start_index)
        prefix = _prefix_opsd_dataset(dataset, end_index)
        prefix_report = _canonical_prediction_report(
            prefix,
            forecast_horizon,
            rolling_horizons=(),
            max_rolling_folds=max_rolling_folds,
        )
        holdout = prefix_report["holdout_window"]
        expected_start = dataset.timestamps[start_index].astimezone(timezone.utc).isoformat()
        if holdout["holdout_start_utc"] != expected_start:
            raise RuntimeError("seasonal holdout does not match its selected timestamp window")

        signal_reports = {}
        for source_signal, signal in prefix_report["signals"].items():
            comparison = signal["holdout_candidate_evaluations"]
            signal_reports[source_signal] = {
                "canonical_signal_id": signal["canonical_signal_id"],
                "data_provenance": signal["data_provenance"],
                "selected_model": signal["selected_model"],
                "selection_backtest": signal["selection_backtest"],
                "holdout_metrics": signal["holdout_metrics"],
                "holdout_interval_diagnostics": signal["holdout_interval_diagnostics"],
                "interval_method": signal["interval_method"],
                "interval_calibration_mode": signal["interval_calibration_mode"],
                "interval_calibration_samples": signal["interval_calibration_samples"],
                "interval_selection_fold_indices": signal["interval_selection_fold_indices"],
                "interval_calibration_fold_indices": signal["interval_calibration_fold_indices"],
                "candidate_models": [
                    {
                        "model_id": item["model_id"],
                        "model_version": item["model_version"],
                        "selected_for_forecast": item["selected_for_forecast"],
                        "metrics": item["metrics"],
                    }
                    for item in comparison["models"]
                ],
                "excluded_candidates": comparison["excluded_candidates"],
            }

        window_end_exclusive = (
            dataset.timestamps[end_index - 1].astimezone(timezone.utc)
            + timedelta(hours=1)
        )
        reports.append({
            "season": window["season"],
            "window_start_utc": expected_start,
            "window_end_utc_exclusive": window_end_exclusive.isoformat(),
            "training_samples": start_index,
            "training_start_utc": holdout["training_start_utc"],
            "training_end_utc": holdout["training_end_utc"],
            "training_prefix_sha256": training_prefix.data_sha256,
            "holdout_samples": forecast_horizon,
            "signals": signal_reports,
        })

    return {
        "method": "walk_forward_last_complete_block_per_meteorological_season",
        "horizon_hours": forecast_horizon,
        "minimum_training_samples": minimum_training_samples,
        "max_rolling_folds": max_rolling_folds,
        "final_holdout_excluded": True,
        "windows": reports,
    }

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", required=True, help="Path to the OPSD 60-minute single-index CSV")
    parser.add_argument("--region", default="AT", help="OPSD region code (default: AT)")
    parser.add_argument(
        "--signals", nargs="+", choices=("load", "solar", "wind", "price"),
        default=("load", "solar", "wind", "price"),
        help="Signals to require (default: all four)",
    )
    parser.add_argument("--start-utc", type=_utc_bound, help="Inclusive ISO-8601 UTC start")
    parser.add_argument("--end-utc", type=_utc_bound, help="Exclusive ISO-8601 UTC end")
    parser.add_argument("--horizon", type=int, default=24, help="Final chronological holdout / forecast horizon in hours (1–168)")
    parser.add_argument(
        "--rolling-validation", action="store_true",
        help="Also evaluate legacy and canonical forecast candidates on expanding windows",
    )
    parser.add_argument(
        "--rolling-horizons", nargs="+", type=int, default=(1, 6, 24, 168),
        help="Rolling validation horizons in hours (default: 1 6 24 168)",
    )
    parser.add_argument(
        "--max-rolling-folds",
        type=int,
        default=168,
        help=(
            "Maximum canonical rolling-origin folds per signal and horizon, including "
            "forecast selection when --rolling-validation is enabled "
            "(default: 168); first and last complete folds are retained"
        ),
    )
    parser.add_argument(
        "--seasonal-holdout-windows",
        action="store_true",
        help="Evaluate separate walk-forward holdout blocks near the end of each meteorological season",
    )
    parser.add_argument(
        "--max-seasonal-holdout-folds",
        type=int,
        default=12,
        help="Maximum training-only rolling folds used to select a model for each seasonal holdout (default: 12)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.rolling_validation and args.max_rolling_folds < 2:
        parser.error("--max-rolling-folds must be at least 2 when rolling validation is enabled")
    if args.seasonal_holdout_windows and args.max_seasonal_holdout_folds < 2:
        parser.error("--max-seasonal-holdout-folds must be at least 2 when seasonal holdouts are enabled")
    dataset = load_opsd_singleindex_csv(
        args.csv,
        args.region,
        required_signals=tuple(args.signals),
        start_utc=args.start_utc,
        end_utc=args.end_utc,
    )
    bundle = forecast_signals(
        timestamps=dataset.timestamps,
        history=dataset.history,
        units=dataset.units,
        horizon=args.horizon,
        non_negative_signals=tuple(signal for signal in dataset.history if signal != "price"),
    )
    report = {
        "data_provenance": {
            "source": dataset.source_name,
            "version": dataset.source_version,
            "source_url": dataset.source_url,
            "attribution": dataset.attribution,
            "evidence_class": "public_historical_regional_aggregate",
            "measurement_scope": "country_control_area_or_bidding_zone_aggregate",
            "site_telemetry": False,
            "synthetic": False,
            "region_code": dataset.region_code,
            "source_columns": dict(dataset.source_columns),
            "history_sha256": dataset.data_sha256,
            "selected_history_sha256": dataset.data_sha256,
            "observations": len(dataset.timestamps),
            "history_start_utc": dataset.timestamps[0].isoformat(),
            "history_end_utc": dataset.timestamps[-1].isoformat(),
        },
        "evaluation_scope": (
            "One chronological 20% holdout per signal; this is an initial public-data "
            "integration check, not a rolling-origin model qualification."
        ),
        "forecast_horizon_hours": args.horizon,
        "signals": {
            name: {
                "unit": forecast.unit,
                "selected_model": forecast.model_id,
                "beats_baseline": forecast.selected_model_beats_baseline,
                "holdout_mae": forecast.holdout_metrics.mae,
                "holdout_rmse": forecast.holdout_metrics.rmse,
                "holdout_bias": forecast.holdout_metrics.bias_predicted_minus_actual,
                "baseline_metrics": {
                    model: {
                        "mae": metrics.mae,
                        "rmse": metrics.rmse,
                        "bias": metrics.bias_predicted_minus_actual,
                    }
                    for model, metrics in forecast.baseline_metrics.items()
                },
                "first_forecast_utc": forecast.points[0].timestamp.isoformat(),
                "first_forecast_value": forecast.points[0].predicted,
                "last_forecast_value": forecast.points[-1].predicted,
                "uncertainty_method": forecast.uncertainty_method,
                "residual_abs_error_p90": forecast.residual_abs_error_p90,
            }
            for name, forecast in bundle.forecasts.items()
        },
    }
    canonical_horizons = tuple(args.rolling_horizons) if args.rolling_validation else ()
    report["canonical_prediction_service"] = _canonical_prediction_report(
        dataset,
        args.horizon,
        rolling_horizons=canonical_horizons,
        max_rolling_folds=(
            args.max_rolling_folds if args.rolling_validation else None
        ),
    )
    if args.seasonal_holdout_windows:
        report["canonical_prediction_service"]["seasonal_holdout_evaluations"] = (
            _canonical_seasonal_holdout_report(
                dataset,
                args.horizon,
                max_rolling_folds=args.max_seasonal_holdout_folds,
            )
        )
    if args.rolling_validation:
        report["rolling_validation"] = {
            "method": "expanding_window",
            "folds": 4,
            "minimum_training_observations": 72,
            "horizons_hours": list(args.rolling_horizons),
            "signals": {},
        }
        for name, values in dataset.history.items():
            horizon_results = evaluate_signal_rolling(
                dataset.timestamps,
                values,
                horizons=tuple(args.rolling_horizons),
                non_negative=name != "price",
                min_train_size=72,
                folds=4,
            )
            signal_report = {}
            for horizon, models in horizon_results.items():
                baseline_ids = ("persistence", "seasonal_naive_24h")
                ridge = models["ridge_autoregressive"]
                fold_win_count = sum(
                    ridge.folds[index].mae
                    < min(models[baseline_id].folds[index].mae for baseline_id in baseline_ids)
                    for index in range(len(ridge.folds))
                )
                signal_report[str(horizon)] = {
                    "best_by_mean_mae": min(models, key=lambda model_id: models[model_id].mean_mae),
                    "ridge_fold_win_rate_vs_best_baseline": fold_win_count / len(ridge.folds),
                    "models": {
                        model_id: {
                            "mean_mae": score.mean_mae,
                            "mean_rmse": score.mean_rmse,
                            "mean_bias_predicted_minus_actual": score.mean_bias,
                            "folds": [
                                {
                                    "samples": fold.samples,
                                    "mae": fold.mae,
                                    "rmse": fold.rmse,
                                    "bias_predicted_minus_actual": fold.bias_predicted_minus_actual,
                                }
                                for fold in score.folds
                            ],
                        }
                        for model_id, score in models.items()
                    },
                }
            report["rolling_validation"]["signals"][name] = signal_report
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
