from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path as ApiPath, Query
from fastapi.responses import FileResponse

from api.runtime_state import RuntimeState


CameraIdPath = Annotated[
    str,
    ApiPath(
        min_length=1,
        max_length=64,
        pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$"
    )
]
DatePath = Annotated[
    str,
    ApiPath(pattern=r"^\d{4}-\d{2}-\d{2}$")
]
FileNamePath = Annotated[
    str,
    ApiPath(min_length=1, max_length=255)
]


def create_camera_assets_router(
    camera_registry,
    snapshot_root,
    recording_root
):
    router = APIRouter(prefix="/cameras")

    def require_camera(camera_id):
        if camera_registry.get(camera_id) is None:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy camera."
            )

    def snapshot_directories(camera_id):
        directories = [snapshot_root / camera_id]

        if camera_id == camera_registry.default_camera_id:
            directories.append(snapshot_root)

        return directories

    def recording_directories(camera_id):
        directories = [recording_root / camera_id]

        if camera_id == camera_registry.default_camera_id:
            directories.append(recording_root)

        return directories

    @router.get("/{camera_id}/snapshots/latest")
    def latest_snapshot(camera_id: CameraIdPath):
        require_camera(camera_id)
        state = RuntimeState.get(camera_id)

        if state is None or not state.snapshot_path:
            raise HTTPException(
                status_code=404,
                detail="No snapshot is available for this camera."
            )

        file_path = Path(state.snapshot_path)

        if not file_path.exists():
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy ảnh hiện trường."
            )

        return FileResponse(
            file_path,
            media_type="image/jpeg",
            filename=file_path.name
        )

    @router.get("/{camera_id}/snapshots")
    def list_snapshots(
        camera_id: CameraIdPath,
        limit: int = Query(default=10, ge=1, le=100)
    ):
        require_camera(camera_id)
        files = []

        for directory in snapshot_directories(camera_id):
            files.extend(directory.glob("*.jpg"))
            files.extend(directory.glob("*.jpeg"))
            files.extend(directory.glob("*.png"))

        files = sorted(
            set(files),
            key=lambda file: file.stat().st_mtime,
            reverse=True
        )[:limit]
        items = []

        for file_path in files:
            parts = file_path.stem.split("_")
            tracker_id = None
            risk_level = parts[-1] if parts else "unknown"

            try:
                tracker_index = parts.index("tracker")
                tracker_id = parts[tracker_index + 1]
            except (ValueError, IndexError):
                pass

            items.append({
                "camera_id": camera_id,
                "filename": file_path.name,
                "tracker_id": tracker_id,
                "risk_level": risk_level.upper(),
                "timestamp": file_path.stat().st_mtime,
                "url": (
                    f"/cameras/{camera_id}/snapshots/"
                    f"{file_path.name}"
                )
            })

        return {
            "camera_id": camera_id,
            "count": len(items),
            "items": items
        }

    @router.get("/{camera_id}/snapshots/{filename}")
    def snapshot_file(
        camera_id: CameraIdPath,
        filename: FileNamePath
    ):
        require_camera(camera_id)
        safe_filename = Path(filename).name

        if (
            safe_filename != filename
            or not safe_filename.lower().endswith(
                (".jpg", ".jpeg", ".png")
            )
        ):
            raise HTTPException(
                status_code=400,
                detail="Tên tệp ảnh hiện trường không hợp lệ."
            )

        file_path = None

        for directory in snapshot_directories(camera_id):
            candidate = (directory / safe_filename).resolve()

            if (
                candidate.parent == directory.resolve()
                and candidate.exists()
            ):
                file_path = candidate
                break

        if file_path is None:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy ảnh hiện trường."
            )

        media_type = (
            "image/png"
            if file_path.suffix.lower() == ".png"
            else "image/jpeg"
        )
        return FileResponse(file_path, media_type=media_type)

    @router.get("/{camera_id}/recordings/dates")
    def recording_dates(camera_id: CameraIdPath):
        require_camera(camera_id)
        dates = set()

        for directory in recording_directories(camera_id):
            if not directory.exists():
                continue

            for folder in directory.iterdir():
                if not folder.is_dir():
                    continue

                try:
                    datetime.strptime(folder.name, "%Y-%m-%d")
                    dates.add(folder.name)
                except ValueError:
                    continue

        return {
            "camera_id": camera_id,
            "dates": sorted(dates, reverse=True)
        }

    @router.get("/{camera_id}/recordings")
    def recordings(
        camera_id: CameraIdPath,
        date: Annotated[
            str,
            Query(pattern=r"^\d{4}-\d{2}-\d{2}$")
        ]
    ):
        require_camera(camera_id)

        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Ngày của bản ghi không hợp lệ."
            )

        files = []

        for directory in recording_directories(camera_id):
            date_dir = directory / date

            if date_dir.exists():
                files.extend(date_dir.glob("*.mp4"))

        files = sorted(set(files), key=lambda file: file.name)
        items = [
            {
                "camera_id": camera_id,
                "filename": file_path.name,
                "start_time": file_path.stem[:8].replace("-", ":"),
                "url": (
                    f"/cameras/{camera_id}/recordings/"
                    f"{date}/{file_path.name}"
                )
            }
            for file_path in files
        ]
        return {
            "camera_id": camera_id,
            "date": date,
            "count": len(items),
            "items": items
        }

    @router.get("/{camera_id}/recordings/{date}/{filename}")
    def recording_file(
        camera_id: CameraIdPath,
        date: DatePath,
        filename: FileNamePath
    ):
        require_camera(camera_id)

        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Ngày của bản ghi không hợp lệ."
            )

        safe_filename = Path(filename).name

        if (
            safe_filename != filename
            or not safe_filename.lower().endswith(".mp4")
        ):
            raise HTTPException(
                status_code=400,
                detail="Tên tệp bản ghi không hợp lệ."
            )

        file_path = None

        for directory in recording_directories(camera_id):
            date_dir = (directory / date).resolve()
            candidate = (date_dir / safe_filename).resolve()

            if candidate.parent == date_dir and candidate.exists():
                file_path = candidate
                break

        if file_path is None:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy tệp bản ghi."
            )

        return FileResponse(
            path=file_path,
            media_type="video/mp4",
            filename=None,
            content_disposition_type="inline"
        )

    return router
