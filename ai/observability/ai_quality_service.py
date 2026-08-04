import time

from settings.app_settings import AppSettings
from storage.alert_reader import AlertReader


class AIQualityService:

    reviewed_statuses = {
        "acknowledged",
        "resolved",
        "false_positive",
        "true_positive",
        "missed"
    }
    confirmed_statuses = {"resolved", "true_positive"}

    def __init__(self, alert_reader=None, clock=None):
        self.alert_reader = alert_reader or AlertReader()
        self.clock = clock or time.time

    def build(self, camera_id=None, days=None):
        days = self._window_days(days)
        observation_hours = days * 24
        since = self.clock() - (days * 86400)
        rows = self.alert_reader.quality_counts(camera_id, since)
        summary = self._summarize(rows, observation_hours)

        return {
            "generated_at": self.clock(),
            "window_days": days,
            "observation_hours": observation_hours,
            "camera_id": camera_id,
            "status": self._status(summary),
            "minimum_labeled_alerts": (
                AppSettings.AI_QUALITY_MIN_LABELED_ALERTS
            ),
            "targets": {
                "precision_proxy": (
                    AppSettings.AI_QUALITY_TARGET_PRECISION
                ),
                "recall_proxy": AppSettings.AI_QUALITY_TARGET_RECALL,
                "review_coverage": (
                    AppSettings.AI_QUALITY_TARGET_REVIEW_COVERAGE
                )
            },
            "summary": summary,
            "by_camera": self._breakdown(
                rows,
                "camera_id",
                observation_hours
            ),
            "by_risk": self._breakdown(
                rows,
                "risk_level",
                observation_hours
            ),
            "by_event_type": self._breakdown(
                rows,
                "event_type",
                observation_hours
            ),
            "note": (
                "Các chỉ số là proxy từ nhãn vận hành. Recall chỉ có ý nghĩa "
                "khi người vận hành ghi nhận đầy đủ sự cố bị bỏ sót."
            )
        }

    def _window_days(self, days):
        if days is None:
            days = AppSettings.AI_QUALITY_WINDOW_DAYS

        return max(1, min(365, int(days)))

    def _breakdown(self, rows, field, observation_hours):
        grouped = {}

        for row in rows:
            key = str(row.get(field) or "unknown").lower()
            grouped.setdefault(key, []).append(row)

        return [
            {
                field: key,
                **self._summarize(group_rows, observation_hours)
            }
            for key, group_rows in sorted(grouped.items())
        ]

    def _summarize(self, rows, observation_hours):
        total = 0
        confirmed = 0
        false_positive = 0
        missed = 0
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
            elif review_status == "missed":
                missed += count

        pending = max(0, total - reviewed)
        labeled = confirmed + false_positive + missed
        precision_proxy = self._ratio(
            confirmed,
            confirmed + false_positive
        )
        recall_proxy = self._ratio(confirmed, confirmed + missed)
        f1_proxy = self._f1(precision_proxy, recall_proxy)
        review_coverage = self._ratio(reviewed, total)
        false_positive_rate = self._ratio(
            false_positive,
            confirmed + false_positive
        )

        return {
            "alerts": total,
            "reviewed": reviewed,
            "labeled": labeled,
            "pending_review": pending,
            "confirmed": confirmed,
            "false_positive": false_positive,
            "missed": missed,
            "precision_proxy": precision_proxy,
            "recall_proxy": recall_proxy,
            "f1_proxy": f1_proxy,
            "review_coverage": review_coverage,
            "false_positive_rate": false_positive_rate,
            "false_positives_per_hour": round(
                false_positive / max(1, observation_hours),
                4
            )
        }

    @staticmethod
    def _ratio(numerator, denominator):
        if denominator <= 0:
            return None

        return round(numerator / denominator, 4)

    @staticmethod
    def _f1(precision, recall):
        if precision is None or recall is None:
            return None

        if precision + recall <= 0:
            return 0.0

        return round(2 * precision * recall / (precision + recall), 4)

    @staticmethod
    def _status(summary):
        minimum = AppSettings.AI_QUALITY_MIN_LABELED_ALERTS

        if summary["labeled"] < minimum:
            return "insufficient_data"

        precision_proxy = summary["precision_proxy"] or 0
        recall_proxy = summary["recall_proxy"] or 0
        review_coverage = summary["review_coverage"] or 0

        if (
            precision_proxy >= AppSettings.AI_QUALITY_TARGET_PRECISION
            and recall_proxy >= AppSettings.AI_QUALITY_TARGET_RECALL
            and review_coverage
            >= AppSettings.AI_QUALITY_TARGET_REVIEW_COVERAGE
        ):
            return "healthy"

        return "needs_attention"
