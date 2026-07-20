import json
from pathlib import Path

from evaluation.metrics import ExpectedEvent


DEFAULT_MONITORED_EVENTS = {
    "person_in_restricted_zone",
    "person_running",
    "person_standing_long",
    "person_fall_detected",
    "person_lying_still"
}


def load_manifest(path):
    manifest_path = Path(path).resolve()
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    scenarios = data.get("scenarios")

    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError("Manifest must contain a non-empty scenarios list.")

    monitored_events = set(
        data.get("monitored_events") or DEFAULT_MONITORED_EVENTS
    )
    default_thresholds = data.get("default_thresholds", {})

    if not isinstance(default_thresholds, dict):
        raise ValueError("default_thresholds must be an object.")

    normalized = []
    scenario_ids = set()

    for scenario in scenarios:
        scenario_id = str(scenario.get("id", "")).strip()

        if not scenario_id or scenario_id in scenario_ids:
            raise ValueError("Scenario ids must be unique and non-empty.")

        video = (manifest_path.parent / scenario["video"]).resolve()

        if not video.exists():
            raise ValueError(f"Video not found: {video}")

        expected = [
            ExpectedEvent(
                event=str(item["event"]),
                start_second=float(item["start_second"]),
                end_second=float(item["end_second"]),
                risk=(
                    str(item["risk"]).lower()
                    if item.get("risk")
                    else None
                )
            )
            for item in scenario.get("expected", [])
        ]

        for item in expected:
            if item.start_second < 0 or item.end_second < item.start_second:
                raise ValueError(
                    f"Invalid event window in scenario {scenario_id}."
                )

        scenario_ids.add(scenario_id)
        legacy_zone = scenario.get("zone", [])
        zones = scenario.get("zones")

        if zones is None:
            zones = (
                [
                    {
                        "name": "Evaluation zone",
                        "type": "restricted",
                        "points": legacy_zone
                    }
                ]
                if len(legacy_zone) >= 3
                else []
            )

        normalized.append(
            {
                "id": scenario_id,
                "video": video,
                "camera_id": str(
                    scenario.get("camera_id", scenario_id)
                ),
                "zones": zones,
                "thresholds": {
                    **default_thresholds,
                    **scenario.get("thresholds", {})
                },
                "expected": expected
            }
        )

    return {
        "manifest_path": manifest_path,
        "monitored_events": monitored_events,
        "scenarios": normalized
    }
