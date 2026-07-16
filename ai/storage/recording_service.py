import shutil
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path

import imageio_ffmpeg


class RecordingService:
    def __init__(
        self,
        fps: int = 15,
        segment_seconds: int = 300,
        retention_days: int = 7,
        camera_id: str | None = None
    ):
        self.fps = fps
        self.segment_seconds = segment_seconds
        self.retention_days = retention_days

        self.base_dir = (
            Path(__file__).resolve().parents[1]
            / "recordings"
        )

        if camera_id:
            self.base_dir = self.base_dir / camera_id

        self.base_dir.mkdir(parents=True, exist_ok=True)

        self.process = None
        self.segment_started_at = 0.0
        self.current_file = None
        self.frame_width = None
        self.frame_height = None

        self.ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()

    def write(self, frame):
        if frame is None:
            return

        height, width = frame.shape[:2]

        if self.process is None:
            self._start_segment(width, height)

        if (
            width != self.frame_width
            or height != self.frame_height
            or time.time() - self.segment_started_at >= self.segment_seconds
        ):
            self._close_segment()
            self._start_segment(width, height)

        try:
            self.process.stdin.write(frame.tobytes())
        except (BrokenPipeError, OSError):
            self._close_segment()
            self._start_segment(width, height)

    def _start_segment(self, width: int, height: int):
        now = datetime.now()

        date_dir = self.base_dir / now.strftime("%Y-%m-%d")
        date_dir.mkdir(parents=True, exist_ok=True)

        filename = now.strftime("%H-%M-%S") + ".mp4"
        output_path = date_dir / filename

        command = [
            self.ffmpeg_path,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-pix_fmt", "bgr24",
            "-s", f"{width}x{height}",
            "-r", str(self.fps),
            "-i", "-",
            "-an",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "25",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output_path)
        ]

        self.process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        self.segment_started_at = time.time()
        self.current_file = output_path
        self.frame_width = width
        self.frame_height = height

        print(f"[RECORDING] Bắt đầu ghi: {output_path}")

        self.cleanup_old_recordings()

    def _close_segment(self):
        if self.process is None:
            return

        try:
            if self.process.stdin:
                self.process.stdin.close()

            self.process.wait(timeout=10)

        except Exception as error:
            print(f"[RECORDING] Lỗi khi đóng video: {error}")

            try:
                self.process.kill()
            except Exception:
                pass

        finally:
            if self.current_file:
                print(f"[RECORDING] Đã lưu: {self.current_file}")

            self.process = None
            self.current_file = None

    def cleanup_old_recordings(self):
        cutoff_date = datetime.now().date() - timedelta(
            days=self.retention_days
        )

        for folder in self.base_dir.iterdir():
            if not folder.is_dir():
                continue

            try:
                folder_date = datetime.strptime(
                    folder.name,
                    "%Y-%m-%d"
                ).date()
            except ValueError:
                continue

            if folder_date < cutoff_date:
                shutil.rmtree(folder, ignore_errors=True)
                print(f"[RECORDING] Đã xóa thư mục cũ: {folder}")

    def close(self):
        self._close_segment()
