import shutil
import subprocess
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import cv2
import imageio_ffmpeg

from settings.app_settings import AppSettings
from storage.alert_repository import AlertRepository


class IncidentClipService:

    def __init__(
        self,
        camera_id,
        alert_repository=None,
        base_dir=None,
        clip_writer=None,
        clock=None
    ):
        self.camera_id = camera_id
        self.alert_repository = alert_repository or AlertRepository()
        self.base_dir = Path(base_dir or (
            Path(__file__).resolve().parents[1] / "incidents"
        ))
        self.camera_dir = self.base_dir / camera_id
        self.camera_dir.mkdir(parents=True, exist_ok=True)
        self.pre_seconds = AppSettings.INCIDENT_CLIP_PRE_SECONDS
        self.post_seconds = AppSettings.INCIDENT_CLIP_POST_SECONDS
        self.retention_days = AppSettings.INCIDENT_CLIP_RETENTION_DAYS
        self.jpeg_quality = AppSettings.INCIDENT_CLIP_JPEG_QUALITY
        self.fps = max(1.0, float(AppSettings.PROCESS_FPS))
        self.clock = clock or time.time
        self.clip_writer = clip_writer or self._write_clip
        self.prebuffer = deque()
        self.active_jobs = {}
        self.executor = ThreadPoolExecutor(
            max_workers=2,
            thread_name_prefix=f"incident-{camera_id}"
        )
        self.closed = False
        self.cleanup_old_clips()

    def capture_frame(self, frame, timestamp=None):
        if self.closed or frame is None:
            return

        timestamp = float(timestamp or self.clock())
        success, encoded = cv2.imencode(
            ".jpg",
            frame,
            [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
        )

        if not success:
            return

        frame_item = (timestamp, encoded.tobytes())
        self.prebuffer.append(frame_item)
        self._trim_prebuffer(timestamp)
        completed = []

        for alert_id, job in self.active_jobs.items():
            job["frames"].append(frame_item)

            if timestamp >= job["capture_until"]:
                completed.append(alert_id)

        for alert_id in completed:
            self._submit_job(self.active_jobs.pop(alert_id))

    def start_alert(self, alert_id, alert, timestamp=None):
        if self.closed or alert_id in self.active_jobs:
            return False

        timestamp = float(timestamp or self.clock())
        frames = list(self.prebuffer)
        started_at = frames[0][0] if frames else timestamp
        self.active_jobs[alert_id] = {
            "alert_id": int(alert_id),
            "event_type": getattr(alert, "event_type", "unknown"),
            "frames": frames,
            "started_at": started_at,
            "capture_until": timestamp + self.post_seconds
        }
        return True

    def close(self):
        if self.closed:
            return

        self.closed = True

        for job in list(self.active_jobs.values()):
            self._submit_job(job)

        self.active_jobs.clear()
        self.executor.shutdown(wait=True)
        self.cleanup_old_clips()

    def cleanup_old_clips(self):
        cutoff = datetime.now().date() - timedelta(
            days=self.retention_days
        )

        for folder in self.camera_dir.iterdir():
            if not folder.is_dir():
                continue

            try:
                folder_date = datetime.strptime(
                    folder.name,
                    "%Y-%m-%d"
                ).date()
            except ValueError:
                continue

            if folder_date < cutoff:
                shutil.rmtree(folder, ignore_errors=True)

    def _trim_prebuffer(self, timestamp):
        cutoff = timestamp - self.pre_seconds

        while self.prebuffer and self.prebuffer[0][0] < cutoff:
            self.prebuffer.popleft()

    def _submit_job(self, job):
        if not job["frames"]:
            return

        future = self.executor.submit(self._finalize_job, job)
        future.add_done_callback(self._report_failure)

    def _finalize_job(self, job):
        ended_at = job["frames"][-1][0]
        started_at = job["started_at"]
        date_dir = self.camera_dir / datetime.fromtimestamp(
            started_at
        ).strftime("%Y-%m-%d")
        date_dir.mkdir(parents=True, exist_ok=True)
        filename = (
            f"alert-{job['alert_id']}-"
            f"{datetime.fromtimestamp(started_at).strftime('%H-%M-%S')}.mp4"
        )
        output_path = date_dir / filename
        duration = max(0.0, ended_at - started_at)
        effective_fps = self.fps

        if duration > 0 and len(job["frames"]) > 1:
            effective_fps = min(
                self.fps,
                max(0.01, (len(job["frames"]) - 1) / duration)
            )

        self.clip_writer(
            job["frames"],
            output_path,
            round(effective_fps, 3)
        )
        relative_path = output_path.relative_to(self.base_dir)
        self.alert_repository.update_clip(
            job["alert_id"],
            relative_path,
            started_at,
            ended_at
        )
        return output_path

    @staticmethod
    def _write_clip(frames, output_path, fps):
        command = [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-y",
            "-f", "image2pipe",
            "-vcodec", "mjpeg",
            "-r", str(fps),
            "-i", "-",
            "-an",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "24",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output_path)
        ]
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )

        try:
            for _, frame_bytes in frames:
                process.stdin.write(frame_bytes)

            process.stdin.close()
            return_code = process.wait(timeout=60)

            if return_code != 0:
                raise RuntimeError(
                    f"FFmpeg exited with code {return_code}."
                )
        except Exception:
            process.kill()
            output_path.unlink(missing_ok=True)
            raise

    @staticmethod
    def _report_failure(future):
        try:
            future.result()
        except Exception as error:
            print(f"[INCIDENT CLIP] Không thể lưu clip: {error}")
