import json
import os
import re
from dataclasses import asdict, dataclass

from settings.app_settings import AppSettings


CAMERA_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


@dataclass(frozen=True)
class CameraConfig:
    camera_id: str
    name: str
    source: str | int
    confidence: float
    running_speed_threshold: float
    running_max_aspect_ratio: float
    person_bbox_edge_margin_ratio: float
    person_bbox_max_area_ratio: float
    standing_speed_threshold: float
    standing_duration_seconds: float
    support_surface_overlap_ratio: float
    support_surface_confirmation_seconds: float
    support_surface_missing_grace_seconds: float
    loitering_seconds: float
    crowd_count_threshold: int
    crowd_confirmation_seconds: float
    wrong_way_direction_x: float
    wrong_way_direction_y: float
    wrong_way_min_displacement_ratio: float
    wrong_way_confirmation_seconds: float
    unattended_object_seconds: float
    unattended_person_distance_ratio: float
    unattended_max_speed_threshold: float
    fight_distance_ratio: float
    fight_speed_threshold: float
    fight_confirmation_seconds: float
    climbing_vertical_ratio: float
    climbing_confirmation_seconds: float
    fall_aspect_ratio_threshold: float
    fall_torso_angle_threshold: float
    fall_vertical_speed_threshold: float
    fall_strong_drop_speed_threshold: float
    fall_upright_transition_seconds: float
    fall_impact_confirmation_window_seconds: float
    fall_confirmation_seconds: float
    fall_drop_window_seconds: float
    fall_alert_hold_seconds: float
    lying_duration_seconds: float
    lying_max_speed_threshold: float
    lying_motion_grace_seconds: float
    action_missing_grace_seconds: float


CALIBRATION_FIELDS = frozenset(
    field_name
    for field_name in CameraConfig.__dataclass_fields__
    if field_name not in {"camera_id", "name", "source"}
)


def _number(item, key, default, minimum, maximum=None):
    value = item.get(key, default)

    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{key} must be a number.")

    if value < minimum or (maximum is not None and value > maximum):
        range_text = (
            f"between {minimum} and {maximum}"
            if maximum is not None
            else f"at least {minimum}"
        )
        raise ValueError(f"{key} must be {range_text}.")

    return value


def _camera_config(camera_id, name, source, item=None):
    item = item or {}
    return CameraConfig(
        camera_id=camera_id,
        name=name,
        source=source,
        confidence=_number(
            item,
            "confidence",
            AppSettings.CONFIDENCE,
            0.01,
            1.0
        ),
        running_speed_threshold=_number(
            item,
            "running_speed_threshold",
            AppSettings.RUNNING_SPEED_THRESHOLD,
            0
        ),
        running_max_aspect_ratio=_number(
            item,
            "running_max_aspect_ratio",
            AppSettings.RUNNING_MAX_ASPECT_RATIO,
            0.1,
            5
        ),
        person_bbox_edge_margin_ratio=_number(
            item,
            "person_bbox_edge_margin_ratio",
            AppSettings.PERSON_BBOX_EDGE_MARGIN_RATIO,
            0,
            0.2
        ),
        person_bbox_max_area_ratio=_number(
            item,
            "person_bbox_max_area_ratio",
            AppSettings.PERSON_BBOX_MAX_AREA_RATIO,
            0.1,
            1
        ),
        standing_speed_threshold=_number(
            item,
            "standing_speed_threshold",
            AppSettings.STANDING_SPEED_THRESHOLD,
            0
        ),
        standing_duration_seconds=_number(
            item,
            "standing_duration_seconds",
            AppSettings.STANDING_DURATION_SECONDS,
            0
        ),
        support_surface_overlap_ratio=_number(
            item,
            "support_surface_overlap_ratio",
            AppSettings.SUPPORT_SURFACE_OVERLAP_RATIO,
            0.05,
            1
        ),
        support_surface_confirmation_seconds=_number(
            item,
            "support_surface_confirmation_seconds",
            AppSettings.SUPPORT_SURFACE_CONFIRMATION_SECONDS,
            0,
            10
        ),
        support_surface_missing_grace_seconds=_number(
            item,
            "support_surface_missing_grace_seconds",
            AppSettings.SUPPORT_SURFACE_MISSING_GRACE_SECONDS,
            0,
            10
        ),
        loitering_seconds=_number(
            item,
            "loitering_seconds",
            AppSettings.LOITERING_SECONDS,
            0
        ),
        crowd_count_threshold=int(_number(
            item,
            "crowd_count_threshold",
            AppSettings.CROWD_COUNT_THRESHOLD,
            2,
            100
        )),
        crowd_confirmation_seconds=_number(
            item,
            "crowd_confirmation_seconds",
            AppSettings.CROWD_CONFIRMATION_SECONDS,
            0
        ),
        wrong_way_direction_x=_number(
            item,
            "wrong_way_direction_x",
            AppSettings.WRONG_WAY_DIRECTION_X,
            -1,
            1
        ),
        wrong_way_direction_y=_number(
            item,
            "wrong_way_direction_y",
            AppSettings.WRONG_WAY_DIRECTION_Y,
            -1,
            1
        ),
        wrong_way_min_displacement_ratio=_number(
            item,
            "wrong_way_min_displacement_ratio",
            AppSettings.WRONG_WAY_MIN_DISPLACEMENT_RATIO,
            0,
            1
        ),
        wrong_way_confirmation_seconds=_number(
            item,
            "wrong_way_confirmation_seconds",
            AppSettings.WRONG_WAY_CONFIRMATION_SECONDS,
            0
        ),
        unattended_object_seconds=_number(
            item,
            "unattended_object_seconds",
            AppSettings.UNATTENDED_OBJECT_SECONDS,
            0
        ),
        unattended_person_distance_ratio=_number(
            item,
            "unattended_person_distance_ratio",
            AppSettings.UNATTENDED_PERSON_DISTANCE_RATIO,
            0,
            1
        ),
        unattended_max_speed_threshold=_number(
            item,
            "unattended_max_speed_threshold",
            AppSettings.UNATTENDED_MAX_SPEED_THRESHOLD,
            0
        ),
        fight_distance_ratio=_number(
            item,
            "fight_distance_ratio",
            AppSettings.FIGHT_DISTANCE_RATIO,
            0,
            1
        ),
        fight_speed_threshold=_number(
            item,
            "fight_speed_threshold",
            AppSettings.FIGHT_SPEED_THRESHOLD,
            0
        ),
        fight_confirmation_seconds=_number(
            item,
            "fight_confirmation_seconds",
            AppSettings.FIGHT_CONFIRMATION_SECONDS,
            0
        ),
        climbing_vertical_ratio=_number(
            item,
            "climbing_vertical_ratio",
            AppSettings.CLIMBING_VERTICAL_RATIO,
            0,
            1
        ),
        climbing_confirmation_seconds=_number(
            item,
            "climbing_confirmation_seconds",
            AppSettings.CLIMBING_CONFIRMATION_SECONDS,
            0
        ),
        fall_aspect_ratio_threshold=_number(
            item,
            "fall_aspect_ratio_threshold",
            AppSettings.FALL_ASPECT_RATIO_THRESHOLD,
            0.1
        ),
        fall_torso_angle_threshold=_number(
            item,
            "fall_torso_angle_threshold",
            AppSettings.FALL_TORSO_ANGLE_THRESHOLD,
            0,
            90
        ),
        fall_vertical_speed_threshold=_number(
            item,
            "fall_vertical_speed_threshold",
            AppSettings.FALL_VERTICAL_SPEED_THRESHOLD,
            0
        ),
        fall_strong_drop_speed_threshold=_number(
            item,
            "fall_strong_drop_speed_threshold",
            AppSettings.FALL_STRONG_DROP_SPEED_THRESHOLD,
            0
        ),
        fall_upright_transition_seconds=_number(
            item,
            "fall_upright_transition_seconds",
            AppSettings.FALL_UPRIGHT_TRANSITION_SECONDS,
            0.1,
            5
        ),
        fall_impact_confirmation_window_seconds=_number(
            item,
            "fall_impact_confirmation_window_seconds",
            AppSettings.FALL_IMPACT_CONFIRMATION_WINDOW_SECONDS,
            0.1,
            5
        ),
        fall_confirmation_seconds=_number(
            item,
            "fall_confirmation_seconds",
            AppSettings.FALL_CONFIRMATION_SECONDS,
            0
        ),
        fall_drop_window_seconds=_number(
            item,
            "fall_drop_window_seconds",
            AppSettings.FALL_DROP_WINDOW_SECONDS,
            0.1
        ),
        fall_alert_hold_seconds=_number(
            item,
            "fall_alert_hold_seconds",
            AppSettings.FALL_ALERT_HOLD_SECONDS,
            0
        ),
        lying_duration_seconds=_number(
            item,
            "lying_duration_seconds",
            AppSettings.LYING_DURATION_SECONDS,
            0.1
        ),
        lying_max_speed_threshold=_number(
            item,
            "lying_max_speed_threshold",
            AppSettings.LYING_MAX_SPEED_THRESHOLD,
            0
        ),
        lying_motion_grace_seconds=_number(
            item,
            "lying_motion_grace_seconds",
            AppSettings.LYING_MOTION_GRACE_SECONDS,
            0
        ),
        action_missing_grace_seconds=_number(
            item,
            "action_missing_grace_seconds",
            AppSettings.ACTION_MISSING_GRACE_SECONDS,
            0,
            5
        )
    )


def load_camera_configs():
    raw_configs = os.getenv("CAMERAS_JSON", "").strip()

    if not raw_configs:
        return [
            _camera_config(
                os.getenv("CAMERA_ID", "camera-01"),
                AppSettings.CAMERA_NAME,
                AppSettings.CAMERA_SOURCE
            )
        ]

    parsed = json.loads(raw_configs)

    if not isinstance(parsed, list) or not parsed:
        raise ValueError("CAMERAS_JSON must be a non-empty JSON array.")

    configs = []
    camera_ids = set()

    for item in parsed:
        if not isinstance(item, dict):
            raise ValueError("Each camera configuration must be an object.")

        camera_id = str(item.get("id", "")).strip().lower()
        name = str(item.get("name", camera_id)).strip()
        source = item.get("source")

        if not CAMERA_ID_PATTERN.fullmatch(camera_id):
            raise ValueError(
                f"Invalid camera id: {camera_id}."
            )

        if camera_id in camera_ids:
            raise ValueError(f"Duplicate camera id: {camera_id}.")

        if source is None or str(source).strip() == "":
            raise ValueError(
                f"Camera {camera_id} must define a source."
            )

        camera_ids.add(camera_id)
        configs.append(
            _camera_config(
                camera_id,
                name or camera_id,
                source,
                item
            )
        )

    return configs


def with_camera_overrides(config, overrides):
    if not isinstance(overrides, dict):
        raise ValueError("Camera thresholds must be an object.")

    unknown_fields = set(overrides) - CALIBRATION_FIELDS

    if unknown_fields:
        names = ", ".join(sorted(unknown_fields))
        raise ValueError(f"Unsupported calibration fields: {names}.")

    values = asdict(config)
    values.update(overrides)
    return _camera_config(
        config.camera_id,
        config.name,
        config.source,
        values
    )
