from dataclasses import dataclass


@dataclass(frozen=True)
class ExpectedEvent:
    event: str
    start_second: float
    end_second: float
    risk: str | None = None


@dataclass(frozen=True)
class ObservedEvent:
    event: str
    timestamp: float
    risk: str | None = None
    tracker_id: int | None = None


def calculate_metrics(
    expected_events,
    observed_events,
    duration_seconds,
    tolerance_seconds=1.0
):
    matched_observations = set()
    matches = []
    missed = []

    for expected_index, expected in enumerate(expected_events):
        candidates = []

        for observed_index, observed in enumerate(observed_events):
            if observed_index in matched_observations:
                continue

            if observed.event != expected.event:
                continue

            if expected.risk and observed.risk != expected.risk:
                continue

            if not (
                expected.start_second - tolerance_seconds
                <= observed.timestamp
                <= expected.end_second + tolerance_seconds
            ):
                continue

            target_time = (
                expected.start_second + expected.end_second
            ) / 2
            candidates.append(
                (
                    abs(observed.timestamp - target_time),
                    observed_index,
                    observed
                )
            )

        if not candidates:
            missed.append(expected_index)
            continue

        _, observed_index, observed = min(candidates)
        matched_observations.add(observed_index)
        matches.append(
            {
                "expected_index": expected_index,
                "observed_index": observed_index,
                "latency_seconds": round(
                    max(0.0, observed.timestamp - expected.start_second),
                    3
                )
            }
        )

    false_positive_indices = [
        index
        for index in range(len(observed_events))
        if index not in matched_observations
    ]
    true_positives = len(matches)
    false_positives = len(false_positive_indices)
    false_negatives = len(missed)
    precision = _safe_ratio(
        true_positives,
        true_positives + false_positives
    )
    recall = _safe_ratio(
        true_positives,
        true_positives + false_negatives
    )
    f1 = _safe_ratio(2 * precision * recall, precision + recall)
    duration_hours = duration_seconds / 3600

    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_positives_per_hour": round(
            _safe_ratio(false_positives, duration_hours),
            4
        ),
        "matches": matches,
        "missed_expected_indices": missed,
        "false_positive_indices": false_positive_indices
    }


def aggregate_metrics(results):
    true_positives = sum(
        item["metrics"]["true_positives"]
        for item in results
    )
    false_positives = sum(
        item["metrics"]["false_positives"]
        for item in results
    )
    false_negatives = sum(
        item["metrics"]["false_negatives"]
        for item in results
    )
    duration_seconds = sum(item["duration_seconds"] for item in results)
    processed_frames = sum(item["processed_frames"] for item in results)
    processing_seconds = sum(item["processing_seconds"] for item in results)
    precision = _safe_ratio(
        true_positives,
        true_positives + false_positives
    )
    recall = _safe_ratio(
        true_positives,
        true_positives + false_negatives
    )

    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(
            _safe_ratio(2 * precision * recall, precision + recall),
            4
        ),
        "false_positives_per_hour": round(
            _safe_ratio(false_positives, duration_seconds / 3600),
            4
        ),
        "processing_fps": round(
            _safe_ratio(processed_frames, processing_seconds),
            2
        ),
        "video_hours": round(duration_seconds / 3600, 4),
        "scenario_count": len(results)
    }


def _safe_ratio(numerator, denominator):
    return numerator / denominator if denominator else 0.0
