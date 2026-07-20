import sys
import unittest
from pathlib import Path


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from localization.vietnamese import (
    action_label,
    object_label,
    risk_label,
    translate_legacy_text
)


class VietnameseLocalizationTests(unittest.TestCase):

    def test_domain_labels_are_vietnamese(self):
        self.assertEqual(risk_label("critical"), "NGHIÊM TRỌNG")
        self.assertEqual(object_label("person"), "Người")
        self.assertEqual(action_label("send_alert"), "Gửi cảnh báo")

    def test_translates_dynamic_legacy_officer_summary(self):
        text = (
            "1 person(s) are currently visible. "
            "Person ID 5 is inside the restricted zone for approximately "
            "5.6 seconds."
        )

        translated = translate_legacy_text(text)

        self.assertIn("Hiện phát hiện 1 người", translated)
        self.assertIn("ID 5", translated)
        self.assertIn("5.6 giây", translated)
        self.assertNotIn("person", translated.lower())

    def test_translates_legacy_recommendation(self):
        translated = translate_legacy_text(
            "Immediate verification is recommended. Security personnel "
            "should check the restricted area and confirm whether the "
            "access is authorized."
        )

        self.assertEqual(
            translated,
            "Cần xác minh ngay. Nhân viên an ninh nên kiểm tra khu vực cấm "
            "và xác nhận người này có được phép ra vào hay không."
        )


if __name__ == "__main__":
    unittest.main()
