import math
import threading
import time
from collections import defaultdict


class PrometheusMetrics:

    content_type = "text/plain; version=0.0.4; charset=utf-8"

    def __init__(self, clock=None):
        self.clock = clock or time.time
        self.started_at = self.clock()
        self.lock = threading.Lock()
        self.requests = defaultdict(
            lambda: {"count": 0, "duration_seconds": 0.0}
        )

    def observe_request(
        self,
        method,
        route,
        status_code,
        duration_seconds
    ):
        key = (
            str(method).upper(),
            str(route or "unmatched"),
            str(int(status_code))
        )

        with self.lock:
            item = self.requests[key]
            item["count"] += 1
            item["duration_seconds"] += max(
                0.0,
                float(duration_seconds)
            )

    def render(
        self,
        camera_health,
        alert_counts,
        notification_counts,
        quality
    ):
        lines = []
        self._metric_header(
            lines,
            "security_ai_process_uptime_seconds",
            "Seconds since the API process metrics registry started.",
            "gauge"
        )
        self._sample(
            lines,
            "security_ai_process_uptime_seconds",
            max(0, self.clock() - self.started_at)
        )
        self._render_requests(lines)
        self._render_cameras(lines, camera_health)
        self._render_alerts(lines, alert_counts)
        self._render_notifications(lines, notification_counts)
        self._render_quality(lines, quality)
        return "\n".join(lines) + "\n"

    def _render_requests(self, lines):
        self._metric_header(
            lines,
            "security_ai_http_requests_total",
            "HTTP requests processed by the API.",
            "counter"
        )
        self._metric_header(
            lines,
            "security_ai_http_request_duration_seconds",
            "HTTP request processing duration as a summary.",
            "summary"
        )

        with self.lock:
            requests = {
                key: value.copy()
                for key, value in self.requests.items()
            }

        for key, value in sorted(requests.items()):
            method, route, status_code = key
            labels = {
                "method": method,
                "route": route,
                "status_code": status_code
            }
            self._sample(
                lines,
                "security_ai_http_requests_total",
                value["count"],
                labels
            )
            self._sample(
                lines,
                "security_ai_http_request_duration_seconds_count",
                value["count"],
                labels
            )
            self._sample(
                lines,
                "security_ai_http_request_duration_seconds_sum",
                value["duration_seconds"],
                labels
            )

    def _render_cameras(self, lines, camera_health):
        definitions = {
            "security_ai_camera_up": (
                "Whether the camera worker is running and connected.",
                "gauge"
            ),
            "security_ai_camera_processing_fps": (
                "Current AI processing frames per second.",
                "gauge"
            ),
            "security_ai_camera_frames_processed_total": (
                "Frames processed by each camera worker.",
                "counter"
            ),
            "security_ai_camera_reconnect_attempts_total": (
                "Camera reconnect attempts.",
                "counter"
            ),
            "security_ai_camera_last_frame_age_seconds": (
                "Age of the latest camera frame in seconds.",
                "gauge"
            )
        }

        for name, (help_text, metric_type) in definitions.items():
            self._metric_header(lines, name, help_text, metric_type)

        for camera in camera_health.get("cameras", []):
            camera_id = camera.get("camera_id", "unknown")
            labels = {"camera_id": camera_id}
            source_health = camera.get("camera") or {}
            is_up = (
                camera.get("status") == "running"
                and bool(source_health.get("connected"))
            )
            self._sample(
                lines,
                "security_ai_camera_up",
                1 if is_up else 0,
                labels
            )
            self._sample(
                lines,
                "security_ai_camera_processing_fps",
                camera.get("processing_fps", 0),
                labels
            )
            self._sample(
                lines,
                "security_ai_camera_frames_processed_total",
                camera.get("frames_processed", 0),
                labels
            )
            self._sample(
                lines,
                "security_ai_camera_reconnect_attempts_total",
                source_health.get("reconnect_attempts", 0),
                labels
            )

            age = source_health.get("last_frame_age_seconds")

            if age is not None:
                self._sample(
                    lines,
                    "security_ai_camera_last_frame_age_seconds",
                    age,
                    labels
                )

    def _render_alerts(self, lines, alert_counts):
        self._metric_header(
            lines,
            "security_ai_alert_records_total",
            "Persisted AI alert records by review state.",
            "gauge"
        )

        for row in alert_counts:
            self._sample(
                lines,
                "security_ai_alert_records_total",
                row["count"],
                {
                    "camera_id": row["camera_id"] or "unknown",
                    "risk_level": row["risk_level"] or "unknown",
                    "review_status": row["review_status"] or "new"
                }
            )

    def _render_notifications(self, lines, notification_counts):
        self._metric_header(
            lines,
            "security_ai_notification_deliveries",
            "Notification delivery records by channel and status.",
            "gauge"
        )

        for row in notification_counts:
            self._sample(
                lines,
                "security_ai_notification_deliveries",
                row["count"],
                {
                    "camera_id": row["camera_id"],
                    "channel": row["channel"],
                    "status": row["status"]
                }
            )

    def _render_quality(self, lines, quality):
        definitions = {
            "security_ai_review_coverage_ratio": (
                "Share of alert records reviewed by an operator."
            ),
            "security_ai_precision_proxy_ratio": (
                "Resolved share among fully classified alert records."
            ),
            "security_ai_false_positive_ratio": (
                "False-positive share among human-reviewed alert records."
            )
        }

        for name, help_text in definitions.items():
            self._metric_header(lines, name, help_text, "gauge")

        for item in quality.get("by_camera", []):
            labels = {"camera_id": item["camera_id"]}
            values = {
                "security_ai_review_coverage_ratio": (
                    item.get("review_coverage")
                ),
                "security_ai_precision_proxy_ratio": (
                    item.get("precision_proxy")
                ),
                "security_ai_false_positive_ratio": (
                    item.get("false_positive_rate")
                )
            }

            for name, value in values.items():
                if value is not None:
                    self._sample(lines, name, value, labels)

    @staticmethod
    def _metric_header(lines, name, help_text, metric_type):
        lines.extend([
            f"# HELP {name} {help_text}",
            f"# TYPE {name} {metric_type}"
        ])

    @classmethod
    def _sample(cls, lines, name, value, labels=None):
        number = cls._number(value)

        if labels:
            rendered_labels = ",".join(
                f'{key}="{cls._escape_label(label)}"'
                for key, label in sorted(labels.items())
            )
            lines.append(f"{name}{{{rendered_labels}}} {number}")
            return

        lines.append(f"{name} {number}")

    @staticmethod
    def _escape_label(value):
        return (
            str(value)
            .replace("\\", "\\\\")
            .replace("\n", "\\n")
            .replace('"', '\\"')
        )

    @staticmethod
    def _number(value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            number = 0.0

        if not math.isfinite(number):
            return "0"

        if number.is_integer():
            return str(int(number))

        return format(number, ".12g")
