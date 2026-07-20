import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from tools.camera_soak_test import validate_args


class CameraSoakTests(unittest.TestCase):

    def test_soak_arguments_accept_eight_to_twenty_four_hour_runs(self):
        for hours in (8, 24):
            args = self._args(hours)
            validate_args(args)

    def test_soak_arguments_reject_invalid_limits(self):
        invalid = [
            self._args(0),
            self._args(73),
            self._args(8, sample_fps=0),
            self._args(8, minimum_success_rate=1.1),
            self._args(8, maximum_consecutive_failures=-1)
        ]

        for args in invalid:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    validate_args(args)

    @staticmethod
    def _args(
        duration_hours,
        sample_fps=1,
        minimum_success_rate=0.95,
        maximum_consecutive_failures=30
    ):
        return SimpleNamespace(
            duration_hours=duration_hours,
            sample_fps=sample_fps,
            checkpoint_seconds=60,
            minimum_success_rate=minimum_success_rate,
            maximum_consecutive_failures=(
                maximum_consecutive_failures
            )
        )


if __name__ == "__main__":
    unittest.main()
