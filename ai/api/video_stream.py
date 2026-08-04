import asyncio
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from app import SecurityAIApp
from api.runtime_state import RuntimeState
from detection.camera import Camera
from security_state.state_builder import StateBuilder
from settings.app_settings import AppSettings
from storage.recording_service import RecordingService
from storage.incident_clip_service import IncidentClipService
from alerts.alert_status import AlertStatus


class VideoStream:

    def __init__(
        self,
        event_bus=None,
        camera_config=None,
        zone_provider=None,
        notification_service=None
    ):
        self.event_bus = event_bus
        self.zone_provider = zone_provider
        self.notification_service = notification_service
        self.camera_config = camera_config
        self.state_builder = StateBuilder()
        self.camera_id = (
            camera_config.camera_id
            if camera_config is not None
            else "camera-01"
        )
        self.camera_name = (
            camera_config.name
            if camera_config is not None
            else AppSettings.CAMERA_NAME
        )
        self.camera_source = (
            camera_config.source
            if camera_config is not None
            else AppSettings.CAMERA_SOURCE
        )

        self.snapshot_dir = (
            Path(__file__).resolve().parents[1]
            / "snapshots"
            / self.camera_id
        )
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)

        self.last_snapshot_time = 0.0
        self.latest_snapshot_path = None

        self.app = None
        self.recording_service = None
        self.incident_clip_service = None
        self.event_loop = None
        self.last_vision_publish_at = 0.0

        self.stop_event = threading.Event()
        self.worker = None

        self.frame_condition = threading.Condition()
        self.latest_frame_bytes = None
        self.frame_sequence = 0

        self.capture_condition = threading.Condition()
        self.capture_worker = None
        self.latest_camera_frame = None
        self.capture_sequence = 0
        self.processed_capture_sequence = -1
        self.latest_frame_mode = False

        self.health_lock = threading.Lock()
        self.health_data = {
            "status": "stopped",
            "running": False,
            "started_at": None,
            "last_frame_at": None,
            "last_processed_at": None,
            "frames_processed": 0,
            "processing_fps": 0.0,
            "last_error": None
        }

    def start(self, event_loop=None):
        if self.worker is not None and self.worker.is_alive():
            return

        self.event_loop = event_loop
        self.stop_event.clear()
        self._update_health(
            status="starting",
            running=True,
            started_at=time.time(),
            last_error=None
        )

        self.worker = threading.Thread(
            target=self._run,
            name="security-ai-camera-worker",
            daemon=True
        )
        self.worker.start()

    def stop(self, timeout=15):
        self._update_health(status="stopping")
        self.stop_event.set()

        with self.frame_condition:
            self.frame_condition.notify_all()

        if self.worker is not None:
            self.worker.join(timeout=timeout)

        if self.worker is not None and self.worker.is_alive():
            self._update_health(
                status="stop_timeout",
                last_error="Camera worker did not stop in time."
            )

    def generate_frames(self):
        last_sequence = -1

        while not self.stop_event.is_set():
            with self.frame_condition:
                self.frame_condition.wait_for(
                    lambda: (
                        self.frame_sequence != last_sequence
                        or self.stop_event.is_set()
                    ),
                    timeout=1
                )

                if self.stop_event.is_set():
                    break

                frame_bytes = self.latest_frame_bytes
                last_sequence = self.frame_sequence

            if frame_bytes is None:
                frame_bytes = self._build_status_frame()

            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n"
                + frame_bytes
                + b"\r\n"
            )

    def current_frame(self):
        with self.frame_condition:
            frame_bytes = self.latest_frame_bytes

        return frame_bytes or self._build_status_frame()

    def health(self):
        with self.health_lock:
            result = self.health_data.copy()

        result["camera"] = (
            self.app.camera.status()
            if self.app is not None
            else {
                "name": self.camera_name,
                "source": self._safe_configured_source(
                    self.camera_source
                ),
                "connected": False,
                "last_frame_at": None,
                "last_frame_age_seconds": None,
                "last_error": None,
                "connected_at": None,
                "disconnected_at": None,
                "reconnect_attempts": 0,
                "successful_reconnects": 0,
                "consecutive_failures": 0,
                "last_reconnect_at": None,
                "next_reconnect_at": None,
                "next_reconnect_in_seconds": 0.0,
                "rtsp_transport": None
            }
        )
        result["process_fps_target"] = AppSettings.PROCESS_FPS
        result["preview"] = {
            "max_width": AppSettings.STREAM_MAX_WIDTH,
            "jpeg_quality": AppSettings.STREAM_JPEG_QUALITY
        }
        result["latest_frame_mode"] = self.latest_frame_mode
        result["capture_sequence"] = self.capture_sequence
        result["camera_id"] = self.camera_id
        result["recording_enabled"] = AppSettings.RECORDING_ENABLED
        result["recording_mode"] = AppSettings.RECORDING_MODE
        result["media_gateway"] = {
            "enabled": AppSettings.MEDIA_GATEWAY_ENABLED,
            "path": AppSettings.MEDIA_PATH
        }
        result["snapshot_enabled"] = AppSettings.SNAPSHOT_ENABLED
        result["incident_clips"] = {
            "enabled": AppSettings.INCIDENT_CLIP_ENABLED,
            "pre_seconds": AppSettings.INCIDENT_CLIP_PRE_SECONDS,
            "post_seconds": AppSettings.INCIDENT_CLIP_POST_SECONDS
        }
        result["thresholds"] = {
            "motion_reference_width": (
                AppSettings.MOTION_REFERENCE_WIDTH
            ),
            "confidence": getattr(
                self.camera_config,
                "confidence",
                AppSettings.CONFIDENCE
            ),
            "running_speed_threshold": getattr(
                self.camera_config,
                "running_speed_threshold",
                AppSettings.RUNNING_SPEED_THRESHOLD
            ),
            "running_max_aspect_ratio": getattr(
                self.camera_config,
                "running_max_aspect_ratio",
                AppSettings.RUNNING_MAX_ASPECT_RATIO
            ),
            "person_bbox_edge_margin_ratio": getattr(
                self.camera_config,
                "person_bbox_edge_margin_ratio",
                AppSettings.PERSON_BBOX_EDGE_MARGIN_RATIO
            ),
            "person_bbox_max_area_ratio": getattr(
                self.camera_config,
                "person_bbox_max_area_ratio",
                AppSettings.PERSON_BBOX_MAX_AREA_RATIO
            ),
            "standing_speed_threshold": getattr(
                self.camera_config,
                "standing_speed_threshold",
                AppSettings.STANDING_SPEED_THRESHOLD
            ),
            "standing_duration_seconds": getattr(
                self.camera_config,
                "standing_duration_seconds",
                AppSettings.STANDING_DURATION_SECONDS
            ),
            "loitering_seconds": getattr(
                self.camera_config,
                "loitering_seconds",
                AppSettings.LOITERING_SECONDS
            ),
            "crowd_count_threshold": getattr(
                self.camera_config,
                "crowd_count_threshold",
                AppSettings.CROWD_COUNT_THRESHOLD
            ),
            "crowd_confirmation_seconds": getattr(
                self.camera_config,
                "crowd_confirmation_seconds",
                AppSettings.CROWD_CONFIRMATION_SECONDS
            ),
            "wrong_way_direction": [
                getattr(
                    self.camera_config,
                    "wrong_way_direction_x",
                    AppSettings.WRONG_WAY_DIRECTION_X
                ),
                getattr(
                    self.camera_config,
                    "wrong_way_direction_y",
                    AppSettings.WRONG_WAY_DIRECTION_Y
                )
            ],
            "unattended_object_seconds": getattr(
                self.camera_config,
                "unattended_object_seconds",
                AppSettings.UNATTENDED_OBJECT_SECONDS
            ),
            "fight_confirmation_seconds": getattr(
                self.camera_config,
                "fight_confirmation_seconds",
                AppSettings.FIGHT_CONFIRMATION_SECONDS
            ),
            "climbing_confirmation_seconds": getattr(
                self.camera_config,
                "climbing_confirmation_seconds",
                AppSettings.CLIMBING_CONFIRMATION_SECONDS
            ),
            "fall_aspect_ratio_threshold": getattr(
                self.camera_config,
                "fall_aspect_ratio_threshold",
                AppSettings.FALL_ASPECT_RATIO_THRESHOLD
            ),
            "fall_torso_angle_threshold": getattr(
                self.camera_config,
                "fall_torso_angle_threshold",
                AppSettings.FALL_TORSO_ANGLE_THRESHOLD
            ),
            "fall_vertical_speed_threshold": getattr(
                self.camera_config,
                "fall_vertical_speed_threshold",
                AppSettings.FALL_VERTICAL_SPEED_THRESHOLD
            ),
            "fall_confirmation_seconds": getattr(
                self.camera_config,
                "fall_confirmation_seconds",
                AppSettings.FALL_CONFIRMATION_SECONDS
            ),
            "lying_duration_seconds": getattr(
                self.camera_config,
                "lying_duration_seconds",
                AppSettings.LYING_DURATION_SECONDS
            ),
            "lying_motion_grace_seconds": getattr(
                self.camera_config,
                "lying_motion_grace_seconds",
                AppSettings.LYING_MOTION_GRACE_SECONDS
            ),
            "action_missing_grace_seconds": getattr(
                self.camera_config,
                "action_missing_grace_seconds",
                AppSettings.ACTION_MISSING_GRACE_SECONDS
            )
        }
        result["pose"] = {
            "enabled": AppSettings.POSE_ENABLED,
            "model": AppSettings.POSE_MODEL_PATH,
            "interval_frames": AppSettings.POSE_INTERVAL_FRAMES
        }
        return result

    def _run(self):
        try:
            self._update_health(status="initializing")
            self.app = SecurityAIApp(
                camera=Camera(
                    source=self.camera_source,
                    name=self.camera_name
                ),
                camera_id=self.camera_id,
                zone_provider=self.zone_provider,
                camera_config=self.camera_config
            )
            self.latest_frame_mode = (
                AppSettings.CAMERA_LATEST_FRAME_ENABLED
                and Camera._is_network_source(self.app.camera.source)
            )

            if self.latest_frame_mode:
                self._start_capture_worker()

            if (
                AppSettings.RECORDING_ENABLED
                and AppSettings.RECORDING_MODE == "processed"
            ):
                self.recording_service = RecordingService(
                    fps=max(1, int(round(AppSettings.PROCESS_FPS))),
                    segment_seconds=(
                        AppSettings.RECORDING_SEGMENT_SECONDS
                    ),
                    retention_days=(
                        AppSettings.RECORDING_RETENTION_DAYS
                    ),
                    camera_id=self.camera_id
                )

            if AppSettings.INCIDENT_CLIP_ENABLED:
                self.incident_clip_service = IncidentClipService(
                    self.camera_id,
                    alert_repository=self.app.alert_repository
                )

            self._update_health(status="running")

            while not self.stop_event.is_set():
                cycle_started_at = time.monotonic()
                success, frame = self._read_camera_frame()

                if not success:
                    self._update_health(
                        status="camera_offline",
                        last_error=self.app.camera.last_error
                    )
                    self._notify_stream_clients()
                    self.stop_event.wait(0.25)
                    continue

                try:
                    self._process_frame(frame)
                except Exception as error:
                    self._update_health(
                        status="degraded",
                        last_error=str(error)
                    )
                    print(f"[VIDEO] Processing error: {error}")
                    self.stop_event.wait(1)
                    continue

                self._limit_processing_rate(cycle_started_at)

        except Exception as error:
            self._update_health(
                status="failed",
                running=False,
                last_error=str(error)
            )
            print(f"[VIDEO] Worker failed: {error}")
        finally:
            if self.recording_service is not None:
                self.recording_service.close()

            if self.incident_clip_service is not None:
                self.incident_clip_service.close()

            if self.app is not None:
                self.app.camera.release()

            self._stop_capture_worker()

            if self.app is not None:
                self.app.shutdown()

            self._update_health(
                status="stopped",
                running=False
            )
            self._notify_stream_clients()

    def _process_frame(self, frame):
        detections = self.app.inference.run(frame)
        tracked_detections = self.app.tracking_service.process(
            detections
        )
        tracked_objects = self.app.object_manager.update(
            tracked_detections
        )
        behavior_states = self.app.behavior_service.process(
            tracked_objects,
            frame.shape
        )
        pose_observations = []
        pose_estimator = getattr(self.app, "pose_estimator", None)

        if pose_estimator is not None:
            pose_observations = pose_estimator.estimate(
                frame,
                tracked_objects
            )

        action_service = getattr(
            self.app,
            "action_recognition_service",
            None
        )

        if action_service is not None:
            behavior_states = action_service.process(
                behavior_states,
                pose_observations,
                frame.shape
            )

        events = self.app.event_service.process(behavior_states)
        risk_states = self.app.risk_service.process(behavior_states)
        alerts = self.app.alert_service.process(risk_states)
        decisions = self.app.decision_engine.decide(risk_states)

        officer_response = self.app.security_officer.analyze(
            behavior_states,
            risk_states,
            alerts,
            decisions
        )

        timeline_items, new_timeline_items = (
            self.app.timeline_engine.update(
                events,
                risk_states,
                alerts,
                decisions
            )
        )

        output = self.app.visualizer.draw(
            frame,
            tracked_detections,
            behavior_states,
            risk_states,
            pose_observations
        )

        if self.recording_service is not None:
            self.recording_service.write(output)

        if self.incident_clip_service is not None:
            self.incident_clip_service.capture_frame(output)

        snapshot_path = self._save_snapshot_if_needed(
            output,
            risk_states
        )

        if snapshot_path:
            self.latest_snapshot_path = snapshot_path

        current_state = self.state_builder.build(
            behavior_states,
            events,
            risk_states,
            alerts,
            decisions,
            officer_response,
            timeline_items,
            snapshot_path=self.latest_snapshot_path,
            camera_id=self.camera_id,
            camera_name=self.camera_name,
            frame_shape=frame.shape
        )
        RuntimeState.set(self.camera_id, current_state)

        self.app.event_logger.log(events, risk_states)

        for alert in alerts:
            alert_id = self.app.alert_repository.save(
                alert,
                camera_id=self.camera_id
            )

            if (
                self.incident_clip_service is not None
                and alert.status in {
                    AlertStatus.CREATED,
                    AlertStatus.UPDATED
                }
            ):
                self.incident_clip_service.start_alert(
                    alert_id,
                    alert,
                    alert.timestamp
                )

            if self.notification_service is not None:
                self.notification_service.enqueue_alert(
                    alert_id,
                    self.camera_id,
                    self.camera_name,
                    alert,
                    snapshot_path
                )

        if new_timeline_items:
            self._publish_state(current_state)

        self._publish_vision(current_state)

        frame_bytes = self._encode_preview_frame(output)

        if frame_bytes is not None:
            with self.frame_condition:
                self.latest_frame_bytes = frame_bytes
                self.frame_sequence += 1
                self.frame_condition.notify_all()

        self._mark_frame_processed()

    def _publish_state(self, current_state):
        if (
            self.event_bus is None
            or self.event_loop is None
            or not self.event_loop.is_running()
        ):
            return

        future = asyncio.run_coroutine_threadsafe(
            self.event_bus.publish(
                "state_update",
                {
                    "type": "state_update",
                    "camera_id": self.camera_id,
                    "payload": current_state.__dict__
                }
            ),
            self.event_loop
        )
        future.add_done_callback(self._handle_publish_result)

    def _publish_vision(self, current_state):
        now = time.monotonic()
        minimum_interval = 1.0 / AppSettings.VISION_BROADCAST_FPS

        if now - self.last_vision_publish_at < minimum_interval:
            return

        if (
            self.event_bus is None
            or self.event_loop is None
            or not self.event_loop.is_running()
        ):
            return

        self.last_vision_publish_at = now
        future = asyncio.run_coroutine_threadsafe(
            self.event_bus.publish(
                "vision_update",
                {
                    "type": "vision_update",
                    "camera_id": self.camera_id,
                    "payload": {
                        "timestamp": current_state.stats.get("timestamp"),
                        "frame_width": current_state.stats.get(
                            "frame_width"
                        ),
                        "frame_height": current_state.stats.get(
                            "frame_height"
                        ),
                        "objects": current_state.objects
                    }
                }
            ),
            self.event_loop
        )
        future.add_done_callback(self._handle_publish_result)

    def _handle_publish_result(self, future):
        try:
            future.result()
        except Exception as error:
            print(f"[WEBSOCKET] Broadcast failed: {error}")

    def _save_snapshot_if_needed(self, frame, risk_states):
        if not AppSettings.SNAPSHOT_ENABLED:
            return None

        high_risk_items = [
            risk
            for risk in risk_states
            if risk.risk_level.value in ["high", "critical"]
        ]

        if not high_risk_items:
            return None

        now = time.time()

        if (
            now - self.last_snapshot_time
            < AppSettings.SNAPSHOT_COOLDOWN_SECONDS
        ):
            return None

        highest_risk = max(
            high_risk_items,
            key=lambda item: getattr(item, "score", 0.0)
        )
        filename = (
            f"incident_{int(now)}_"
            f"tracker_{highest_risk.tracker_id}_"
            f"{highest_risk.risk_level.value}.jpg"
        )
        snapshot_path = self.snapshot_dir / filename

        if not cv2.imwrite(str(snapshot_path), frame):
            print("[SNAPSHOT] Cannot save snapshot.")
            return None

        self.last_snapshot_time = now
        print(f"[SNAPSHOT] Saved: {snapshot_path}")
        return str(snapshot_path)

    def _mark_frame_processed(self):
        now = time.time()

        with self.health_lock:
            previous = self.health_data["last_processed_at"]
            processing_fps = 0.0

            if previous is not None and now > previous:
                processing_fps = 1 / (now - previous)

            self.health_data.update(
                {
                    "status": "running",
                    "running": True,
                    "last_frame_at": now,
                    "last_processed_at": now,
                    "frames_processed": (
                        self.health_data["frames_processed"] + 1
                    ),
                    "processing_fps": round(processing_fps, 2),
                    "last_error": None
                }
            )

    def _limit_processing_rate(self, cycle_started_at):
        if AppSettings.PROCESS_FPS <= 0:
            return

        target_seconds = 1 / AppSettings.PROCESS_FPS
        elapsed = time.monotonic() - cycle_started_at
        remaining = target_seconds - elapsed

        if remaining > 0:
            self.stop_event.wait(remaining)

    def _start_capture_worker(self):
        if self.capture_worker is not None and self.capture_worker.is_alive():
            return

        self.capture_worker = threading.Thread(
            target=self._capture_latest_frames,
            name=f"security-ai-capture-{self.camera_id}",
            daemon=True
        )
        self.capture_worker.start()

    def _stop_capture_worker(self):
        self.stop_event.set()

        with self.capture_condition:
            self.capture_condition.notify_all()

        if self.capture_worker is not None:
            self.capture_worker.join(timeout=2)

    def _capture_latest_frames(self):
        while not self.stop_event.is_set():
            success, frame = self.app.camera.read()

            if self.stop_event.is_set():
                break

            if not success or frame is None:
                self._update_health(
                    status="camera_offline",
                    last_error=self.app.camera.last_error
                )
                self.stop_event.wait(0.25)
                continue

            with self.capture_condition:
                self.latest_camera_frame = frame
                self.capture_sequence += 1
                self.capture_condition.notify_all()

    def _read_camera_frame(self):
        if not self.latest_frame_mode:
            return self.app.camera.read()

        with self.capture_condition:
            has_frame = self.capture_condition.wait_for(
                lambda: (
                    self.capture_sequence
                    != self.processed_capture_sequence
                    or self.stop_event.is_set()
                ),
                timeout=1
            )

            if (
                not has_frame
                or self.stop_event.is_set()
                or self.latest_camera_frame is None
            ):
                return False, None

            self.processed_capture_sequence = self.capture_sequence
            return True, self.latest_camera_frame.copy()

    @staticmethod
    def _encode_preview_frame(frame):
        preview = frame
        max_width = AppSettings.STREAM_MAX_WIDTH

        if max_width > 0 and frame.shape[1] > max_width:
            scale = max_width / frame.shape[1]
            preview = cv2.resize(
                frame,
                (
                    max_width,
                    max(1, int(round(frame.shape[0] * scale)))
                ),
                interpolation=cv2.INTER_AREA
            )

        encoded, buffer = cv2.imencode(
            ".jpg",
            preview,
            [cv2.IMWRITE_JPEG_QUALITY, AppSettings.STREAM_JPEG_QUALITY]
        )
        return buffer.tobytes() if encoded else None

    def _build_status_frame(self):
        health = self.health()
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        frame[:] = (24, 18, 12)

        cv2.putText(
            frame,
            "SECURITY AI",
            (70, 120),
            cv2.FONT_HERSHEY_SIMPLEX,
            2,
            (255, 255, 255),
            4
        )
        cv2.putText(
            frame,
            f"Camera status: {health['status']}",
            (70, 220),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.2,
            (0, 180, 255),
            3
        )
        cv2.putText(
            frame,
            health["camera"]["source"],
            (70, 290),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (190, 190, 190),
            2
        )
        cv2.putText(
            frame,
            "The system will reconnect automatically.",
            (70, 370),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (190, 190, 190),
            2
        )

        return self._encode_preview_frame(frame) or b""

    def _notify_stream_clients(self):
        with self.frame_condition:
            self.frame_sequence += 1
            self.frame_condition.notify_all()

    def _update_health(self, **values):
        with self.health_lock:
            self.health_data.update(values)

    @staticmethod
    def _safe_configured_source(source):
        source = str(source)

        if "://" not in source or "@" not in source:
            return source

        scheme, remainder = source.split("://", 1)
        return f"{scheme}://{remainder.split('@', 1)[1]}"
