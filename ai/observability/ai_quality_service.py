import time

from settings.app_settings import AppSettings
from storage.alert_reader import AlertReader


class AIQualityService:

    reviewed_statuses = {
        "acknowledged",
        "resolved",
        "false_positive"
    }
    confirmed_statuses = {"resolved"}

    def __init__(self, alert_reader=None, clock=None):
        self.alert_reader = alert_reader or AlertReader()
        self.clock = clock or time.time

    def build(self, camera_id=None, days=None):
        days = self._window_days(days)
        since = self.clock() - (days * 86400)
        rows = self.alert_reader.quality_counts(camera_id, since)
        summary = self._summarize(rows)
        by_camera = self._breakdown(rows, "camera_id")
        by_risk = self._breakdown(rows, "risk_level")

        return {
            "generated_at": self.clock(),
            "window_days": days,
            "camera_id": camera_id,
            "status": self._status(summary),
            "minimum_labeled_alerts": (
                AppSettings.AI_QUALITY_MIN_LABELED_ALERTS
            ),
            "targets": {
                "precision_proxy": (
                    AppSettings.AI_QUALITY_TARGET_PRECISION
                ),
                "review_coverage": (
                    AppSettings.AI_QUALITY_TARGET_REVIEW_COVERAGE
                )
            },
            "summary": summary,
            "by_camera": by_camera,
            "by_risk": by_risk,
            "note": (
                "Precision proxy chỉ dựa trên cảnh báo đã được phân loại "
                "resolved hoặc false_positive; "
                "không thay thế precision/recall từ tập dữ liệu gán nhãn."
            )
        }

    def _window_days(self, days):
        if days is None:
            days = AppSettings.AI_QUALITY_WINDOW_DAYS

        return max(1, min(365, int(days)))

    def _breakdown(self, rows, field):
        grouped = {}

        for row in rows:
            key = str(row[field] or "unknown").lower()
            grouped.setdefault(key, []).append(row)

        return [
            {
                field: key,
                **self._summarize(group_rows)
            }
            for key, group_rows in sorted(grouped.items())
        ]

    def _summarize(self, rows):
        total = 0
        confirmed = 0
        false_positive = 0
        reviewed = 0

        for row in rows:
            count = int(row["count"])
            review_status = str(
                row.get("review_status") or "new"
            ).lower()
            total += count

            if review_status in self.reviewed_statuses:
                reviewed += count

            if review_status in self.confirmed_statuses:
                confirmed += count
            elif review_status == "false_positive":
                false_positive += count

        pending = max(0, total - reviewed)
        labeled = confirmed + false_positive
        precision_proxy = self._ratio(
            confirmed,
            labeled
        )
        review_coverage = self._ratio(reviewed, total)
        false_positive_rate = self._ratio(false_positive, labeled)

        return {
            "alerts": total,
            "reviewed": reviewed,
            "labeled": labeled,
            "pending_review": pending,
            "confirmed": confirmed,
            "false_positive": false_positive,
            "precision_proxy": precision_proxy,
            "review_coverage": review_coverage,
            "false_positive_rate": false_positive_rate
        }

    @staticmethod
    def _ratio(numerator, denominator):
        if denominator <= 0:
            return None

        return round(numerator / denominator, 4)

    @staticmethod
    def _status(summary):
        minimum = AppSettings.AI_QUALITY_MIN_LABELED_ALERTS

        if summary["labeled"] < minimum:
            return "insufficient_data"

        precision_proxy = summary["precision_proxy"] or 0
        review_coverage = summary["review_coverage"] or 0

        if (
            precision_proxy >= AppSettings.AI_QUALITY_TARGET_PRECISION
            and review_coverage
            >= AppSettings.AI_QUALITY_TARGET_REVIEW_COVERAGE
        ):
            return "healthy"

        return "needs_attention"
