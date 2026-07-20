import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from tools.prepare_urfd import (
    _video_metadata,
    crop_rgb_stream,
    prepare_directory
)


class PrepareUrfdTests(unittest.TestCase):

    @patch("tools.prepare_urfd.subprocess.run")
    @patch("tools.prepare_urfd._video_metadata")
    @patch("tools.prepare_urfd.Path.is_file", return_value=True)
    @patch(
        "tools.prepare_urfd.imageio_ffmpeg.get_ffmpeg_exe",
        return_value="ffmpeg"
    )
    def test_crops_right_rgb_half_from_composite_video(
        self,
        ffmpeg_mock,
        is_file_mock,
        metadata_mock,
        run_mock
    ):
        metadata_mock.side_effect = [
            {
                "fps": 10.0,
                "frames": 3,
                "resolution": "64x32",
                "duration_seconds": 0.3
            },
            {
                "fps": 10.0,
                "frames": 3,
                "resolution": "32x32",
                "duration_seconds": 0.3
            }
        ]

        source = Path(__file__).parent / "source.mp4"
        output = Path(__file__).parent / "rgb.mp4"
        run_mock.return_value = SimpleNamespace(returncode=0, stderr="")
        result = crop_rgb_stream(source, output)
        command = run_mock.call_args.args[0]

        ffmpeg_mock.assert_called_once_with()
        self.assertIn("crop=iw/2:ih:iw/2:0", command)
        is_file_mock.assert_called_once_with()
        self.assertEqual(result["frames"], 3)
        self.assertEqual(result["resolution"], "32x32")
        self.assertEqual(result["source_resolution"], "64x32")

    @patch("tools.prepare_urfd.cv2.VideoCapture")
    def test_reads_video_metadata_and_releases_capture(self, capture_mock):
        capture = Mock()
        capture.isOpened.return_value = True
        capture.get.side_effect = lambda property_id: {
            5: 30,
            7: 150,
            3: 640,
            4: 240
        }[property_id]
        capture_mock.return_value = capture

        metadata = _video_metadata("sample.mp4")

        self.assertEqual(metadata["fps"], 30)
        self.assertEqual(metadata["frames"], 150)
        self.assertEqual(metadata["resolution"], "640x240")
        self.assertEqual(metadata["duration_seconds"], 5)
        capture.release.assert_called_once_with()

    @patch("tools.prepare_urfd.Path.glob", return_value=[])
    def test_prepare_directory_requires_mp4_videos(self, glob_mock):
        with self.assertRaisesRegex(ValueError, "No MP4 videos"):
            prepare_directory("missing", "output")

        glob_mock.assert_called_once_with("*.mp4")

    @patch("tools.prepare_urfd.subprocess.run")
    @patch("tools.prepare_urfd._video_metadata")
    @patch("tools.prepare_urfd.Path.is_file", return_value=False)
    @patch(
        "tools.prepare_urfd.imageio_ffmpeg.get_ffmpeg_exe",
        return_value="ffmpeg"
    )
    def test_reports_ffmpeg_failure(
        self,
        ffmpeg_mock,
        is_file_mock,
        metadata_mock,
        run_mock
    ):
        metadata_mock.return_value = {
            "fps": 30,
            "frames": 150,
            "resolution": "640x240",
            "duration_seconds": 5
        }
        run_mock.return_value = SimpleNamespace(
            returncode=1,
            stderr="encoder failed"
        )

        with self.assertRaisesRegex(ValueError, "encoder failed"):
            crop_rgb_stream("source.mp4", "output.mp4")

        ffmpeg_mock.assert_called_once_with()
        is_file_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
