import asyncio
import sys
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect
)
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    StreamingResponse
)
from pydantic import BaseModel

from api.camera_registry import CameraRegistry
from api.camera_assets import create_camera_assets_router
from api.runtime_state import RuntimeState
from api.websocket_manager import WebSocketManager

from event_bus.event_bus import EventBus

from reports.incident_report_service import IncidentReportService
from reports.report_repository import ReportRepository
from reports.report_exporter import ReportExporter

from storage.alert_reader import AlertReader

from assistant.assistant_context import AssistantContext
from assistant.investigation_assistant import InvestigationAssistant
from assistant.conversation_memory import ConversationMemory
from assistant.session_summary_service import SessionSummaryService
from assistant.incident_investigator import IncidentInvestigator
from assistant.risk_explainer import RiskExplainer
from assistant.timeline_narrator import TimelineNarrator
from assistant.daily_report_service import DailyReportService
from assistant.daily_report_exporter import DailyReportExporter
from assistant.llm.llm_mode import LLMMode
from auth.auth_service import AuthService


SNAPSHOT_DIR = (
    Path(__file__).resolve().parents[1]
    / "snapshots"
)
STATIC_DIR = Path(__file__).resolve().parent / "static"
RECORDINGS_DIR = (
    Path(__file__).resolve().parents[1]
    / "recordings"
)

event_bus = EventBus()
ws_manager = WebSocketManager()
camera_registry = CameraRegistry(event_bus)
video_stream = camera_registry.default_stream


@asynccontextmanager
async def lifespan(application):
    camera_registry.start(asyncio.get_running_loop())

    try:
        yield
    finally:
        camera_registry.stop()


app = FastAPI(
    title="Security AI API",
    version="3.1.0",
    lifespan=lifespan
)
app.include_router(
    create_camera_assets_router(
        camera_registry,
        SNAPSHOT_DIR,
        RECORDINGS_DIR
    )
)

auth_service = AuthService()

incident_report_service = IncidentReportService()
report_repository = ReportRepository()
report_exporter = ReportExporter()
alert_reader = AlertReader()

assistant_context = AssistantContext()
investigation_assistant = InvestigationAssistant()
conversation_memory = ConversationMemory()
session_summary_service = SessionSummaryService()
incident_investigator = IncidentInvestigator()
risk_explainer = RiskExplainer()
timeline_narrator = TimelineNarrator()
daily_report_service = DailyReportService()
daily_report_exporter = DailyReportExporter()

class AskRequest(BaseModel):
    question: str
    camera_id: str | None = None


class LoginRequest(BaseModel):
    username: str
    password: str


PUBLIC_PATHS = {
    "/",
    "/health",
    "/dashboard",
    "/manifest.webmanifest",
    "/service-worker.js",
    "/app-icon.svg",
    "/docs",
    "/openapi.json",
    "/redoc"
}


@app.middleware("http")
async def authentication_middleware(request, call_next):
    path = request.url.path

    if (
        not auth_service.enabled
        or path in PUBLIC_PATHS
        or path.startswith("/auth/")
    ):
        return await call_next(request)

    identity = auth_service.verify_token(
        request.cookies.get(auth_service.cookie_name)
    )

    if identity is None:
        return JSONResponse(
            status_code=401,
            content={"detail": "Authentication required."}
        )

    request.state.user = identity
    return await call_next(request)


async def websocket_state_handler(event_type, payload):
    await ws_manager.broadcast(payload)


event_bus.subscribe(websocket_state_handler)


@app.get("/")
def root():
    health = camera_registry.health()

    return {
        "name": "Security AI API",
        "version": "3.1.0",
        "status": health["status"],
        "auth_enabled": auth_service.enabled
    }


@app.get("/health")
def health():
    result = camera_registry.health()
    result["authentication"] = auth_service.configuration()
    return result


@app.post("/auth/login")
def login(
    credentials: LoginRequest,
    request: Request,
    response: Response
):
    client_id = (
        request.client.host
        if request.client is not None
        else "unknown"
    )
    identity = auth_service.authenticate(
        credentials.username,
        credentials.password,
        client_id
    )

    if identity is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials or too many attempts."
        )

    token = auth_service.create_token(identity)
    response.set_cookie(
        key=auth_service.cookie_name,
        value=token,
        max_age=auth_service.session_seconds,
        httponly=True,
        secure=auth_service.cookie_secure,
        samesite="strict",
        path="/"
    )

    return {
        "authenticated": True,
        "auth_enabled": auth_service.enabled,
        **identity
    }


@app.get("/auth/me")
def current_user(request: Request):
    identity = auth_service.verify_token(
        request.cookies.get(auth_service.cookie_name)
    )

    if identity is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required."
        )

    return {
        "authenticated": True,
        "auth_enabled": auth_service.enabled,
        **identity
    }


@app.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie(
        key=auth_service.cookie_name,
        path="/",
        secure=auth_service.cookie_secure,
        httponly=True,
        samesite="strict"
    )
    return {"authenticated": False}


@app.get("/state")
def get_state():
    state = RuntimeState.get()

    if state is None:
        return {
            "status": "waiting_for_camera",
            "worker": video_stream.health()
        }

    return state.__dict__


@app.get("/video_feed")
def video_feed():
    return StreamingResponse(
        video_stream.generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.get("/dashboard")
def dashboard():
    return FileResponse(STATIC_DIR / "dashboard.html")


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(
        STATIC_DIR / "manifest.webmanifest",
        media_type="application/manifest+json"
    )


def require_camera(camera_id):
    stream = camera_registry.get(camera_id)

    if stream is None:
        raise HTTPException(
            status_code=404,
            detail="Camera not found."
        )

    return stream


@app.get("/cameras")
def cameras():
    return camera_registry.health()


@app.get("/cameras/{camera_id}/health")
def camera_health(camera_id: str):
    return require_camera(camera_id).health()


@app.get("/cameras/{camera_id}/state")
def camera_state(camera_id: str):
    require_camera(camera_id)
    state = RuntimeState.get(camera_id)

    if state is None:
        return {
            "status": "waiting_for_camera",
            "worker": camera_registry.get(camera_id).health()
        }

    return state.__dict__


@app.get("/cameras/{camera_id}/video_feed")
def camera_video_feed(camera_id: str):
    stream = require_camera(camera_id)
    return StreamingResponse(
        stream.generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.post("/cameras/{camera_id}/restart")
async def restart_camera(camera_id: str):
    stream = require_camera(camera_id)
    await asyncio.to_thread(stream.stop)

    if stream.worker is not None and stream.worker.is_alive():
        raise HTTPException(
            status_code=503,
            detail="Camera worker did not stop in time."
        )

    stream.start(asyncio.get_running_loop())
    return {
        "restarted": True,
        "camera_id": camera_id,
        "worker": stream.health()
    }


@app.get("/service-worker.js")
def service_worker():
    return FileResponse(
        STATIC_DIR / "service-worker.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"}
    )


@app.get("/app-icon.svg")
def app_icon():
    return FileResponse(
        STATIC_DIR / "app-icon.svg",
        media_type="image/svg+xml"
    )


@app.get("/alerts/latest")
def latest_alerts(
    limit: int = 10,
    camera_id: str | None = None
):
    rows = alert_reader.get_latest(limit, camera_id)

    return [
        {
            "id": row[0],
            "tracker_id": row[1],
            "object_type": row[2],
            "risk_level": row[3],
            "score": row[4],
            "reason": row[5],
            "timestamp": row[6],
            "status": row[7],
            "camera_id": row[8]
        }
        for row in rows
    ]


@app.get("/analytics/risk-summary")
def risk_summary(camera_id: str | None = None):
    rows = report_repository.count_by_risk(camera_id)

    result = {
        "HIGH": 0,
        "MEDIUM": 0,
        "LOW": 0
    }

    for risk, count in rows:
        result[risk] = count

    return result


@app.get("/reports/current")
def current_report(camera_id: str | None = None):
    return incident_report_service.build_from_state(
        RuntimeState.get(camera_id)
    )


@app.post("/reports/save")
def save_report(camera_id: str | None = None):
    report = incident_report_service.build_from_state(
        RuntimeState.get(camera_id)
    )

    if "error" in report:
        return report

    report_id = report_repository.save(report)

    return {
        "status": "saved",
        "report_id": report_id
    }


@app.get("/reports/latest")
def latest_reports(
    limit: int = 20,
    camera_id: str | None = None
):
    rows = report_repository.get_latest(limit, camera_id)

    return [
        {
            "id": row[0],
            "created_at": row[1],
            "overall_risk": row[2],
            "summary": row[3],
            "recommendation": row[4]
        }
        for row in rows
    ]


@app.get("/reports/{report_id}/pdf")
def export_report_pdf(report_id: int):
    row = report_repository.get_by_id(report_id)

    if row is None:
        return {
            "error": "Report not found"
        }

    pdf_path = report_exporter.export_pdf(row)

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"incident_report_{report_id}.pdf"
    )


@app.get("/reports/{report_id}")
def get_report(report_id: int):
    row = report_repository.get_by_id(report_id)

    if row is None:
        return {
            "error": "Report not found"
        }

    return {
        "id": row[0],
        "created_at": row[1],
        "overall_risk": row[2],
        "summary": row[3],
        "recommendation": row[4],
        "report": row[5]
    }


@app.post("/assistant/ask")
def ask_assistant(request: AskRequest):
    memory = conversation_memory.get_recent()

    context = assistant_context.build(
        RuntimeState.get(request.camera_id),
        memory
    )

    answer = investigation_assistant.answer(
        request.question,
        context
    )

    conversation_memory.add(
        request.question,
        answer
    )

    return {
        "question": request.question,
        "answer": answer,
        "memory_count": len(conversation_memory.get_recent())
    }


@app.post("/assistant/clear-memory")
def clear_assistant_memory():
    conversation_memory.clear()

    return {
        "status": "cleared"
    }


@app.get("/assistant/session-summary")
def assistant_session_summary(camera_id: str | None = None):
    return session_summary_service.build_summary(
        RuntimeState.get(camera_id),
        conversation_memory.get_recent()
    )


@app.get("/assistant/session-summary/ai")
def assistant_session_summary_ai(camera_id: str | None = None):
    summary_data = session_summary_service.build_summary(
        RuntimeState.get(camera_id),
        conversation_memory.get_recent()
    )

    if "error" in summary_data:
        return summary_data

    prompt = session_summary_service.build_prompt(summary_data)

    answer = investigation_assistant.llm_client.generate(
        prompt,
        LLMMode.MEDIUM
    )

    return {
        "summary": answer,
        "data": summary_data
    }


@app.get("/assistant/investigate-report/{report_id}")
def investigate_report(report_id: int):
    row = report_repository.get_by_id(report_id)

    if row is None:
        return {
            "error": "Report not found"
        }

    report = {
        "id": row[0],
        "created_at": row[1],
        "overall_risk": row[2],
        "summary": row[3],
        "recommendation": row[4],
        "report_json": row[5]
    }

    prompt = incident_investigator.build_prompt(report)

    answer = investigation_assistant.llm_client.generate(
        prompt,
        LLMMode.LONG
    )

    return {
        "report_id": report_id,
        "investigation": answer
    }


@app.get("/assistant/explain-risk")
def explain_risk(camera_id: str | None = None):
    prompt = risk_explainer.build_prompt(
        RuntimeState.get(camera_id)
    )

    if prompt is None:
        return {
            "error": "No security state available."
        }

    answer = investigation_assistant.llm_client.generate(
        prompt,
        LLMMode.MEDIUM
    )

    return {
        "explanation": answer
    }


@app.get("/assistant/timeline-narrative")
def timeline_narrative(camera_id: str | None = None):
    prompt = timeline_narrator.build_prompt(
        RuntimeState.get(camera_id)
    )

    if prompt is None:
        return {
            "error": "No security state available."
        }

    answer = investigation_assistant.llm_client.generate(
        prompt,
        LLMMode.MEDIUM
    )

    return {
        "narrative": answer
    }


@app.get("/assistant/search-incidents")
def search_incidents(
    risk: str = "HIGH",
    limit: int = 10,
    camera_id: str | None = None
):
    risk = risk.upper()

    rows = report_repository.search_by_risk(
        risk,
        limit,
        camera_id
    )

    return {
        "risk": risk,
        "count": len(rows),
        "items": [
            {
                "id": row[0],
                "created_at": row[1],
                "overall_risk": row[2],
                "summary": row[3],
                "recommendation": row[4]
            }
            for row in rows
        ]
    }


@app.get("/assistant/daily-report")
def daily_report(camera_id: str | None = None):
    rows = report_repository.get_all_latest(50, camera_id)

    if not rows:
        return {
            "error": "No reports available."
        }

    prompt = daily_report_service.build_prompt(rows)

    answer = investigation_assistant.llm_client.generate(
        prompt,
        LLMMode.LONG
    )

    return {
        "report": answer,
        "count": len(rows)
    }


@app.get("/assistant/daily-report/pdf")
def daily_report_pdf(camera_id: str | None = None):
    rows = report_repository.get_all_latest(50, camera_id)

    if not rows:
        return {
            "error": "No reports available."
        }

    prompt = daily_report_service.build_prompt(rows)

    answer = investigation_assistant.llm_client.generate(
        prompt,
        LLMMode.LONG
    )

    pdf_path = daily_report_exporter.export_pdf(answer)

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename="security_ai_daily_report.pdf"
    )


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    identity = auth_service.verify_token(
        websocket.cookies.get(auth_service.cookie_name)
    )

    if identity is None:
        await websocket.close(code=1008)
        return

    await ws_manager.connect(websocket)

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


@app.get("/snapshots/latest")
def get_latest_snapshot():
    state = RuntimeState.current_state

    if state is None or not state.snapshot_path:
        raise HTTPException(
            status_code=404,
            detail="Chưa có ảnh hiện trường."
        )

    snapshot_path = Path(state.snapshot_path)

    if not snapshot_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy tệp ảnh hiện trường."
        )

    return FileResponse(
        snapshot_path,
        media_type="image/jpeg",
        filename=snapshot_path.name
    )

@app.get("/snapshots/latest-list")
def get_latest_snapshots(limit: int = 10):
    snapshot_dir = (
        Path(__file__).resolve().parents[1]
        / "snapshots"
    )

    files = sorted(
        snapshot_dir.glob("*.jpg"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )[:limit]

    return {
        "count": len(files),
        "items": [
            {
                "filename": file.name,
                "timestamp": file.stat().st_mtime,
                "url": f"/snapshots/file/{file.name}"
            }
            for file in files
        ]
    }

@app.get("/recordings/dates")
def get_recording_dates():
    if not RECORDINGS_DIR.exists():
        return {
            "dates": []
        }

    dates = sorted(
        [
            folder.name
            for folder in RECORDINGS_DIR.iterdir()
            if folder.is_dir()
        ],
        reverse=True
    )

    return {
        "dates": dates
    }


@app.get("/recordings/list")
def list_recordings(date: str):
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Ngày không hợp lệ."
        )

    date_dir = RECORDINGS_DIR / date

    if not date_dir.exists():
        return {
            "date": date,
            "count": 0,
            "items": []
        }

    files = sorted(
        date_dir.glob("*.mp4"),
        key=lambda item: item.name
    )

    items = []

    for file_path in files:
        start_time = file_path.stem.replace("-", ":")

        items.append({
            "filename": file_path.name,
            "start_time": start_time,
            "url": (
                f"/recordings/play/"
                f"{date}/"
                f"{file_path.name}"
            )
        })

    return {
        "date": date,
        "count": len(items),
        "items": items
    }


@app.get("/recordings/play/{date}/{filename}")
def play_recording(date: str, filename: str):
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Ngày không hợp lệ."
        )

    safe_filename = Path(filename).name

    if not safe_filename.lower().endswith(".mp4"):
        raise HTTPException(
            status_code=400,
            detail="Tệp video không hợp lệ."
        )

    file_path = (
        RECORDINGS_DIR
        / date
        / safe_filename
    )

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy đoạn ghi hình."
        )

    return FileResponse(
        path=file_path,
        media_type="video/mp4",
        filename=None,
        content_disposition_type="inline"
    )

@app.get("/snapshots/list")
def list_snapshots(limit: int = 10):
    limit = max(1, min(limit, 100))

    if not SNAPSHOT_DIR.exists():
        return {
            "count": 0,
            "items": []
        }

    files = sorted(
        SNAPSHOT_DIR.glob("*.jpg"),
        key=lambda file: file.stat().st_mtime,
        reverse=True
    )[:limit]

    items = []

    for file_path in files:
        parts = file_path.stem.split("_")

        tracker_id = None
        risk_level = "unknown"

        try:
            tracker_index = parts.index("tracker")
            tracker_id = parts[tracker_index + 1]
        except (ValueError, IndexError):
            pass

        if parts:
            risk_level = parts[-1]

        items.append({
            "filename": file_path.name,
            "tracker_id": tracker_id,
            "risk_level": risk_level.upper(),
            "timestamp": file_path.stat().st_mtime,
            "url": f"/snapshots/file/{file_path.name}"
        })

    return {
        "count": len(items),
        "items": items
    }

@app.get("/snapshots/file/{filename}")
def get_snapshot_file(filename: str):
    safe_filename = Path(filename).name

    if not safe_filename.lower().endswith(
        (".jpg", ".jpeg", ".png")
    ) or safe_filename != filename:
        raise HTTPException(
            status_code=400,
            detail="Tệp ảnh không hợp lệ."
        )

    file_path = (SNAPSHOT_DIR / safe_filename).resolve()

    if file_path.parent != SNAPSHOT_DIR.resolve():
        raise HTTPException(
            status_code=400,
            detail="Đường dẫn ảnh không hợp lệ."
        )

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy ảnh hiện trường."
        )

    media_type = (
        "image/png"
        if file_path.suffix.lower() == ".png"
        else "image/jpeg"
    )

    return FileResponse(
        file_path,
        media_type=media_type
    )
