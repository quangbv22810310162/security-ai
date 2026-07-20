import asyncio
import ipaddress
import json
import secrets
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import httpx

sys.path.append(str(Path(__file__).resolve().parents[1]))

from fastapi import (
    FastAPI,
    HTTPException,
    Query,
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
from pydantic import BaseModel, Field

from api.camera_registry import CameraRegistry
from api.camera_assets import create_camera_assets_router
from api.runtime_state import RuntimeState
from api.websocket_manager import WebSocketManager

from event_bus.event_bus import EventBus

from reports.incident_report_service import IncidentReportService
from reports.report_repository import ReportRepository
from reports.report_exporter import ReportExporter

from storage.alert_reader import AlertReader
from storage.alert_repository import AlertRepository
from audit.audit_repository import AuditRepository
from notifications.notification_service import NotificationService
from notifications.providers import NotificationProviderError
from observability.ai_quality_service import AIQualityService
from observability.operations_service import OperationsService
from observability.prometheus_metrics import PrometheusMetrics
from privacy.data_retention_service import DataRetentionService
from zones.zone_store import ZoneStore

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
from auth.auth_service import AuthService, RegistrationError
from auth.firebase_auth_service import (
    FirebaseAuthenticationError,
    FirebaseAuthService
)
from auth.firebase_auth_proxy import (
    REQUEST_HEADERS as FIREBASE_PROXY_REQUEST_HEADERS,
    RESPONSE_EXCLUDED_HEADERS as FIREBASE_PROXY_RESPONSE_EXCLUDED_HEADERS,
    response_header as firebase_proxy_response_header
)
from settings.app_settings import AppSettings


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
zone_store = ZoneStore()
notification_service = NotificationService()
camera_registry = CameraRegistry(
    event_bus,
    zone_provider=zone_store,
    notification_service=notification_service
)
video_stream = camera_registry.default_stream


@asynccontextmanager
async def lifespan(application):
    application.state.firebase_auth_proxy_client = httpx.AsyncClient(
        follow_redirects=False,
        timeout=20.0
    )
    notification_service.start()
    camera_registry.start(asyncio.get_running_loop())

    try:
        yield
    finally:
        camera_registry.stop()
        notification_service.stop()
        await application.state.firebase_auth_proxy_client.aclose()


app = FastAPI(
    title="Security AI API",
    version="4.1.0",
    docs_url=(
        "/docs"
        if AppSettings.ENVIRONMENT != "production"
        else None
    ),
    redoc_url=(
        "/redoc"
        if AppSettings.ENVIRONMENT != "production"
        else None
    ),
    openapi_url=(
        "/openapi.json"
        if AppSettings.ENVIRONMENT != "production"
        else None
    ),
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
firebase_auth_service = FirebaseAuthService(AppSettings)

incident_report_service = IncidentReportService()
report_repository = ReportRepository()
report_exporter = ReportExporter()
alert_reader = AlertReader()
alert_repository = AlertRepository()
audit_repository = AuditRepository()
ai_quality_service = AIQualityService(alert_reader=alert_reader)
operations_service = OperationsService(
    notification_repository=notification_service.repository
)
prometheus_metrics = PrometheusMetrics()
data_retention_service = DataRetentionService(
    snapshot_root=SNAPSHOT_DIR
)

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
    question: str = Field(min_length=1, max_length=2000)
    camera_id: str | None = None


class LoginRequest(BaseModel):
    username: str
    password: str


class RegistrationRequest(BaseModel):
    username: str
    password: str
    registration_code: str = ""


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class FirebaseSessionRequest(BaseModel):
    id_token: str


class UserUpdateRequest(BaseModel):
    role: str
    is_active: bool
    camera_ids: list[str] = Field(default_factory=list)


class AdminUserCreateRequest(BaseModel):
    username: str
    temporary_password: str = Field(min_length=10, max_length=128)
    role: str = "viewer"
    camera_ids: list[str] = Field(default_factory=list)


class AdminPasswordResetRequest(BaseModel):
    temporary_password: str = Field(min_length=10, max_length=128)


class AlertReviewRequest(BaseModel):
    review_status: str
    note: str = Field(default="", max_length=500)


class ZonePointRequest(BaseModel):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class CameraZoneRequest(BaseModel):
    name: str = Field(default="Vùng cấm", min_length=1, max_length=64)
    type: str = Field(
        default="restricted",
        pattern="^(restricted|safe_lying|climb)$"
    )
    points: list[ZonePointRequest] = Field(min_length=3, max_length=20)


class CameraZonesReplaceRequest(BaseModel):
    zones: list[CameraZoneRequest] = Field(default_factory=list, max_length=5)


class NotificationSubscriptionRequest(BaseModel):
    camera_id: str = Field(min_length=1, max_length=64)
    channel: str = Field(min_length=1, max_length=32)
    destination: str = Field(min_length=1, max_length=128)
    minimum_risk: str = Field(default="high", max_length=32)
    is_active: bool = False


class NotificationTestRequest(BaseModel):
    camera_id: str = Field(min_length=1, max_length=64)
    channel: str = Field(min_length=1, max_length=32)
    destination: str = Field(min_length=1, max_length=128)


class PushSubscriptionRequest(BaseModel):
    camera_id: str = Field(min_length=1, max_length=64)
    device_id: str = Field(
        min_length=16,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$"
    )
    registration_target: str = Field(min_length=20, max_length=4096)
    device_name: str = Field(
        default="Web browser",
        min_length=1,
        max_length=128
    )
    platform: str = Field(default="web", max_length=32)
    minimum_risk: str = Field(default="high", max_length=32)


class PushDeviceRequest(BaseModel):
    camera_id: str = Field(min_length=1, max_length=64)
    device_id: str = Field(
        min_length=16,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$"
    )


PUBLIC_PATHS = {
    "/",
    "/health",
    "/ready",
    "/metrics",
    "/dashboard",
    "/manifest.webmanifest",
    "/service-worker.js",
    "/app-icon.svg",
    "/docs",
    "/openapi.json",
    "/redoc"
}


@app.middleware("http")
async def request_metrics_middleware(request, call_next):
    started_at = time.perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        route_path = getattr(route, "path", "unmatched")
        prometheus_metrics.observe_request(
            request.method,
            route_path,
            status_code,
            time.perf_counter() - started_at
        )


@app.middleware("http")
async def authentication_middleware(request, call_next):
    path = request.url.path

    if (
        not auth_service.enabled
        or path in PUBLIC_PATHS
        or path.startswith(("/auth/", "/__/auth/"))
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

    if identity["must_change_password"]:
        return JSONResponse(
            status_code=428,
            content={"detail": "Password change required."}
        )

    path_parts = path.strip("/").split("/")

    if len(path_parts) >= 2 and path_parts[0] == "cameras":
        camera_id = path_parts[1]

        if not auth_service.can_access_camera(identity, camera_id):
            return JSONResponse(
                status_code=403,
                content={"detail": "Camera access denied."}
            )

    query_camera_id = request.query_params.get("camera_id")

    if (
        query_camera_id
        and not auth_service.can_access_camera(
            identity,
            query_camera_id
        )
    ):
        return JSONResponse(
            status_code=403,
            content={"detail": "Camera access denied."}
        )

    if path.startswith(("/snapshots", "/recordings")):
        default_camera_id = camera_registry.default_camera_id

        if not auth_service.can_access_camera(
            identity,
            default_camera_id
        ):
            return JSONResponse(
                status_code=403,
                content={"detail": "Camera access denied."}
            )

    return await call_next(request)


async def websocket_state_handler(event_type, payload):
    await ws_manager.broadcast(payload)


event_bus.subscribe(websocket_state_handler)


@app.api_route(
    "/__/auth/{auth_path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    include_in_schema=False
)
async def firebase_auth_proxy(auth_path, request: Request):
    upstream_origin = AppSettings.FIREBASE_AUTH_PROXY_TARGET

    if not upstream_origin:
        raise HTTPException(
            status_code=503,
            detail="Firebase auth proxy is not configured."
        )

    upstream_url = f"{upstream_origin}/__/auth/{auth_path}"
    request_headers = {
        name: value
        for name, value in request.headers.items()
        if name.lower() in FIREBASE_PROXY_REQUEST_HEADERS
    }
    proxy_client = request.app.state.firebase_auth_proxy_client

    try:
        upstream_response = await proxy_client.request(
            request.method,
            upstream_url,
            params=list(request.query_params.multi_items()),
            headers=request_headers,
            content=await request.body()
        )
    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Dịch vụ hỗ trợ xác thực Firebase chưa sẵn sàng."
        )

    response = Response(
        content=upstream_response.content,
        status_code=upstream_response.status_code
    )

    for name, value in upstream_response.headers.multi_items():
        if name.lower() in FIREBASE_PROXY_RESPONSE_EXCLUDED_HEADERS:
            continue

        response.headers.append(
            name,
            firebase_proxy_response_header(
                name,
                value,
                AppSettings.FIREBASE_AUTH_PROXY_TARGET,
                str(request.base_url).rstrip("/")
            )
        )

    return response


@app.get("/")
def root():
    health = camera_registry.health()

    return {
        "name": "Security AI API",
        "version": "4.1.0",
        "status": health["status"],
        "auth_enabled": auth_service.enabled
    }


@app.get("/health")
def health():
    result = camera_registry.health()
    return {
        "status": result["status"],
        "version": "4.1.0",
        "camera_count": result["camera_count"],
        "running_count": result["running_count"],
        "offline_count": result["offline_count"],
        "authentication_enabled": auth_service.enabled
    }


@app.get("/ready")
def readiness():
    result = operations_service.readiness(camera_registry.health())
    return JSONResponse(
        status_code=200 if result["ready"] else 503,
        content=result
    )


@app.get("/metrics", include_in_schema=False)
def metrics(request: Request):
    if not AppSettings.METRICS_ENABLED:
        raise HTTPException(status_code=404, detail="Metrics are disabled.")

    expected_token = AppSettings.METRICS_TOKEN

    if expected_token:
        authorization = request.headers.get("authorization", "")
        candidate = (
            authorization[7:]
            if authorization.lower().startswith("bearer ")
            else request.headers.get("x-metrics-token", "")
        )

        if not secrets.compare_digest(candidate, expected_token):
            return JSONResponse(
                status_code=401,
                content={"detail": "Mã truy cập số liệu không hợp lệ."},
                headers={"WWW-Authenticate": "Bearer"}
            )
    elif AppSettings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=503,
            detail="METRICS_TOKEN is required in production."
        )

    content = prometheus_metrics.render(
        camera_registry.health(),
        alert_reader.quality_counts(),
        notification_service.repository.metric_counts(),
        ai_quality_service.build()
    )
    return Response(
        content=content,
        headers={"Content-Type": PrometheusMetrics.content_type}
    )


def client_id(request):
    direct_client = (
        request.client.host
        if request.client is not None
        else "unknown"
    )

    if not AppSettings.TRUST_PROXY_HEADERS:
        return direct_client

    forwarded_for = request.headers.get("x-forwarded-for", "")
    candidate = forwarded_for.split(",", 1)[0].strip()

    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return direct_client


def set_auth_cookie(response, identity):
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


def session_identity(request):
    identity = auth_service.verify_token(
        request.cookies.get(auth_service.cookie_name)
    )

    if identity is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required."
        )

    return identity


def require_role(request, *roles):
    identity = getattr(request.state, "user", None)

    if identity is None:
        identity = session_identity(request)

    if identity["role"] not in roles:
        raise HTTPException(
            status_code=403,
            detail="Bạn không có đủ quyền thực hiện thao tác này."
        )

    return identity


def scoped_camera_id(request, camera_id):
    identity = getattr(request.state, "user", None)

    if identity is None:
        identity = session_identity(request)

    if identity["role"] == "admin" or "*" in identity["camera_ids"]:
        return camera_id

    if camera_id:
        if not auth_service.can_access_camera(identity, camera_id):
            raise HTTPException(
                status_code=403,
                detail="Camera access denied."
            )

        return camera_id

    if len(identity["camera_ids"]) == 1:
        return identity["camera_ids"][0]

    raise HTTPException(
        status_code=400,
        detail="camera_id is required for this account."
    )


def authorize_report(request, report_id):
    camera_id = report_repository.get_camera_id(report_id)

    if camera_id is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy báo cáo.")

    scoped_camera_id(request, camera_id)


def assistant_memory_scope(request, camera_id):
    identity = getattr(request.state, "user", None)

    if identity is None:
        identity = session_identity(request)

    return f"user:{identity['user_id']}:camera:{camera_id}"


def run_ai_generation(generator):
    try:
        result = generator()
    except Exception as error:
        print(f"[ASSISTANT] Generation failed: {error}")
        raise HTTPException(
            status_code=503,
            detail="Trợ lý AI tạm thời chưa sẵn sàng."
        )

    if not str(result or "").strip():
        raise HTTPException(
            status_code=502,
            detail="AI assistant returned an empty response."
        )

    return result


def valid_camera_ids(camera_ids):
    configured_camera_ids = {
        config.camera_id
        for config in camera_registry.configs
    }

    if not set(camera_ids).issubset(configured_camera_ids | {"*"}):
        raise HTTPException(
            status_code=400,
            detail="Unknown camera id."
        )


def record_audit(
    identity,
    action,
    target_type,
    target_id=None,
    camera_id=None,
    details=None
):
    try:
        audit_repository.record(
            identity=identity,
            action=action,
            target_type=target_type,
            target_id=target_id,
            camera_id=camera_id,
            details=details
        )
    except Exception as error:
        print(f"[AUDIT] Cannot record {action}: {error}")


def validated_zones(zone_request):
    zones = []

    for zone in zone_request.zones:
        points = [
            {"x": float(point.x), "y": float(point.y)}
            for point in zone.points
        ]
        unique_points = {
            (round(point["x"], 6), round(point["y"], 6))
            for point in points
        }

        if len(unique_points) < 3:
            raise HTTPException(
                status_code=400,
                detail="Vùng cấm cần ít nhất 3 điểm khác nhau."
            )

        area = abs(
            sum(
                points[index]["x"]
                * points[(index + 1) % len(points)]["y"]
                - points[(index + 1) % len(points)]["x"]
                * points[index]["y"]
                for index in range(len(points))
            )
        ) / 2

        if area < 0.0001:
            raise HTTPException(
                status_code=400,
                detail="Các điểm vùng cấm không tạo thành một đa giác hợp lệ."
            )

        zones.append(
            {
                "name": zone.name.strip(),
                "type": zone.type,
                "points": points
            }
        )

    return zones


@app.get("/auth/config")
def auth_configuration():
    result = auth_service.configuration()
    result["firebase"] = firebase_auth_service.configuration()
    return result


@app.post("/auth/register")
def register(
    registration: RegistrationRequest,
    request: Request,
    response: Response
):
    try:
        identity = auth_service.register(
            registration.username,
            registration.password,
            registration.registration_code,
            client_id(request)
        )
    except RegistrationError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )

    set_auth_cookie(response, identity)
    return {
        "registered": True,
        "authenticated": True,
        **identity
    }


@app.post("/auth/login")
def login(
    credentials: LoginRequest,
    request: Request,
    response: Response
):
    identity = auth_service.authenticate(
        credentials.username,
        credentials.password,
        client_id(request)
    )

    if identity is None:
        raise HTTPException(
            status_code=401,
            detail="Thông tin đăng nhập sai hoặc đã thử quá nhiều lần."
        )

    set_auth_cookie(response, identity)

    return {
        "authenticated": True,
        "auth_enabled": auth_service.enabled,
        **identity
    }


@app.post("/auth/firebase-session")
def firebase_session(
    firebase_request: FirebaseSessionRequest,
    response: Response
):
    try:
        claims = firebase_auth_service.verify_id_token(
            firebase_request.id_token
        )
        identity = auth_service.authenticate_firebase(claims)
    except (
        FirebaseAuthenticationError,
        RegistrationError
    ) as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )

    set_auth_cookie(response, identity)
    return {
        "authenticated": True,
        **identity
    }


@app.get("/auth/me")
def current_user(request: Request):
    identity = session_identity(request)

    return {
        "authenticated": True,
        "auth_enabled": auth_service.enabled,
        **identity
    }


@app.post("/auth/change-password")
def change_password(
    password_request: ChangePasswordRequest,
    request: Request,
    response: Response
):
    identity = session_identity(request)

    try:
        updated_identity = auth_service.change_password(
            identity,
            password_request.current_password,
            password_request.new_password
        )
    except RegistrationError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )

    set_auth_cookie(response, updated_identity)
    return {
        "password_changed": True,
        **updated_identity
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


@app.get("/admin/users")
def admin_users(request: Request):
    require_role(request, "admin")
    return {"users": auth_service.list_users()}


@app.post("/admin/users", status_code=201)
def create_admin_user(
    user_create: AdminUserCreateRequest,
    request: Request
):
    identity = require_role(request, "admin")
    valid_camera_ids(user_create.camera_ids)

    try:
        user = auth_service.create_user(
            user_create.username,
            user_create.temporary_password,
            user_create.role,
            user_create.camera_ids
        )
    except RegistrationError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )

    record_audit(
        identity,
        "user.created",
        "user",
        user["user_id"],
        details={
            "username": user["username"],
            "role": user["role"],
            "camera_ids": user["camera_ids"]
        }
    )

    return {"created": True, "user": user}


@app.patch("/admin/users/{user_id}")
def update_admin_user(
    user_id: int,
    user_update: UserUpdateRequest,
    request: Request
):
    identity = require_role(request, "admin")
    valid_camera_ids(user_update.camera_ids)

    try:
        user = auth_service.update_user(
            identity,
            user_id,
            user_update.role,
            user_update.is_active,
            user_update.camera_ids
        )
    except RegistrationError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )

    record_audit(
        identity,
        "user.updated",
        "user",
        user_id,
        details={
            "username": user["username"],
            "role": user["role"],
            "is_active": user["is_active"],
            "camera_ids": user["camera_ids"]
        }
    )

    return {"updated": True, "user": user}


@app.post("/admin/users/{user_id}/reset-password")
def reset_admin_user_password(
    user_id: int,
    password_reset: AdminPasswordResetRequest,
    request: Request
):
    identity = require_role(request, "admin")

    try:
        user = auth_service.reset_user_password(
            identity,
            user_id,
            password_reset.temporary_password
        )
    except RegistrationError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error)
        )

    record_audit(
        identity,
        "user.password_reset",
        "user",
        user_id,
        details={"username": user["username"]}
    )

    return {"password_reset": True, "user": user}


@app.get("/admin/audit-logs")
def admin_audit_logs(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200)
):
    require_role(request, "admin")
    return {"logs": audit_repository.get_latest(limit)}


@app.get("/admin/operations")
def admin_operations(request: Request):
    require_role(request, "admin")
    return operations_service.build(
        camera_registry.health(),
        notification_service.health(),
        ai_quality_service.build()
    )


@app.get("/admin/data-retention")
def admin_data_retention(request: Request):
    require_role(request, "admin")
    return data_retention_service.preview()


@app.post("/admin/data-retention/run")
def run_admin_data_retention(request: Request):
    identity = require_role(request, "admin")
    result = data_retention_service.cleanup()
    record_audit(
        identity,
        "data_retention.executed",
        "system",
        details={
            "deleted_records": result["deleted_records"],
            "deleted_files": result["deleted_files"]
        }
    )
    return result


@app.get("/state")
def get_state(request: Request):
    scoped_camera_id(request, camera_registry.default_camera_id)
    state = RuntimeState.get()

    if state is None:
        return {
            "status": "waiting_for_camera",
            "worker": video_stream.health()
        }

    return state.__dict__


@app.get("/video_feed")
def video_feed(request: Request):
    scoped_camera_id(request, camera_registry.default_camera_id)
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
            detail="Không tìm thấy camera."
        )

    return stream


@app.get("/cameras")
def cameras(request: Request):
    identity = require_role(
        request,
        "admin",
        "operator",
        "viewer"
    )
    result = camera_registry.health()

    if identity["role"] == "admin" or "*" in identity["camera_ids"]:
        return result

    result["cameras"] = [
        camera
        for camera in result["cameras"]
        if camera["camera_id"] in identity["camera_ids"]
    ]
    result["camera_count"] = len(result["cameras"])
    result["running_count"] = sum(
        camera["status"] == "running"
        for camera in result["cameras"]
    )
    result["offline_count"] = sum(
        camera["status"] in {"failed", "camera_offline", "degraded"}
        for camera in result["cameras"]
    )
    result["default_camera_id"] = (
        result["cameras"][0]["camera_id"]
        if result["cameras"]
        else None
    )
    return result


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
async def restart_camera(camera_id: str, request: Request):
    require_role(request, "admin")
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


@app.get("/cameras/{camera_id}/zones")
def camera_zones(camera_id: str, request: Request):
    require_camera(camera_id)
    require_role(request, "admin", "operator", "viewer")
    return {
        "camera_id": camera_id,
        "zones": zone_store.get(camera_id)
    }


@app.put("/cameras/{camera_id}/zones")
def replace_camera_zones(
    camera_id: str,
    zone_request: CameraZonesReplaceRequest,
    request: Request
):
    require_camera(camera_id)
    identity = require_role(request, "admin", "operator")
    zones = validated_zones(zone_request)
    saved = zone_store.replace(camera_id, zones, identity)

    record_audit(
        identity,
        "camera.zones_updated",
        "camera",
        camera_id,
        camera_id=camera_id,
        details={
            "zone_count": len(saved),
            "zone_types": [zone["type"] for zone in saved],
            "point_counts": [len(zone["points"]) for zone in saved]
        }
    )

    return {
        "updated": True,
        "camera_id": camera_id,
        "zones": saved
    }


@app.get("/notifications/subscriptions")
def notification_subscriptions(
    request: Request,
    camera_id: str
):
    identity = require_role(request, "admin", "operator", "viewer")
    camera_id = scoped_camera_id(request, camera_id)
    require_camera(camera_id)
    subscriptions = notification_service.repository.list_for_user(
        identity["user_id"],
        camera_id
    )
    subscriptions = [
        subscription
        for subscription in subscriptions
        if subscription["channel"] in notification_service.subscription_channels
    ]
    deliveries = notification_service.repository.latest_deliveries(
        identity["user_id"],
        camera_id,
        10
    )
    deliveries = [
        {
            key: value
            for key, value in delivery.items()
            if key not in {"destination", "message"}
        }
        for delivery in deliveries
        if delivery["channel"] in notification_service.valid_channels
    ]
    return {
        "camera_id": camera_id,
        "channels": notification_service.channel_status(),
        "subscriptions": subscriptions,
        "deliveries": deliveries
    }


@app.put("/notifications/subscriptions")
def save_notification_subscription(
    subscription_request: NotificationSubscriptionRequest,
    request: Request
):
    identity = require_role(request, "admin", "operator", "viewer")
    camera_id = scoped_camera_id(
        request,
        subscription_request.camera_id
    )
    require_camera(camera_id)

    try:
        subscription = notification_service.save_subscription(
            identity["user_id"],
            camera_id,
            subscription_request.channel,
            subscription_request.destination,
            subscription_request.minimum_risk,
            subscription_request.is_active
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    record_audit(
        identity,
        "notification.subscription_updated",
        "notification_subscription",
        subscription["id"],
        camera_id=camera_id,
        details={
            "channel": subscription["channel"],
            "minimum_risk": subscription["minimum_risk"],
            "is_active": subscription["is_active"]
        }
    )

    return {"updated": True, "subscription": subscription}


@app.post("/notifications/test")
def test_notification(
    test_request: NotificationTestRequest,
    request: Request
):
    require_role(request, "admin", "operator", "viewer")
    camera_id = scoped_camera_id(request, test_request.camera_id)
    stream = require_camera(camera_id)

    try:
        channel, destination, _ = notification_service.validate_subscription(
            test_request.channel,
            test_request.destination,
            "high",
            False
        )
        notification_service.send_test(
            channel,
            destination,
            stream.camera_name
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except NotificationProviderError as error:
        raise HTTPException(status_code=502, detail=str(error))
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Không thể kết nối nhà cung cấp cảnh báo."
        )

    return {"sent": True, "channel": channel}


@app.get("/push/config")
def push_configuration(request: Request):
    require_role(request, "admin", "operator", "viewer")
    provider = notification_service.providers["push"]
    firebase_configuration = firebase_auth_service.configuration()
    available = bool(
        notification_service.enabled
        and provider.configured
        and firebase_auth_service.available
    )
    return {
        "enabled": notification_service.enabled,
        "available": available,
        "configured": provider.configured,
        "vapid_public_key": (
            AppSettings.FIREBASE_VAPID_PUBLIC_KEY
            if provider.configured
            else ""
        ),
        "firebase": {
            "client": firebase_configuration.get("client", {}),
            "sdk_version": firebase_configuration.get(
                "sdk_version",
                AppSettings.FIREBASE_WEB_SDK_VERSION
            )
        },
        "error": (
            None
            if available
            else "Firebase Push chưa được cấu hình đầy đủ trên máy chủ."
        )
    }


@app.get("/push/subscriptions")
def push_subscriptions(
    request: Request,
    camera_id: str
):
    identity = require_role(request, "admin", "operator", "viewer")
    camera_id = scoped_camera_id(request, camera_id)
    require_camera(camera_id)
    return {
        "camera_id": camera_id,
        "subscriptions": notification_service.repository.list_push_for_user(
            identity["user_id"],
            camera_id
        )
    }


@app.post("/push/subscriptions")
def save_push_subscription(
    push_request: PushSubscriptionRequest,
    request: Request
):
    identity = require_role(request, "admin", "operator", "viewer")
    camera_id = scoped_camera_id(request, push_request.camera_id)
    require_camera(camera_id)

    if not firebase_auth_service.available:
        raise HTTPException(
            status_code=503,
            detail="Firebase Admin SDK chưa sẵn sàng."
        )

    try:
        subscription = notification_service.save_push_subscription(
            identity["user_id"],
            camera_id,
            push_request.device_id,
            push_request.registration_target,
            push_request.device_name,
            push_request.platform,
            push_request.minimum_risk
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    record_audit(
        identity,
        "notification.push_enabled",
        "push_subscription",
        subscription["id"],
        camera_id=camera_id,
        details={
            "device_id": subscription["device_id"],
            "device_name": subscription["device_name"],
            "platform": subscription["platform"],
            "minimum_risk": subscription["minimum_risk"]
        }
    )
    return {"updated": True, "subscription": subscription}


@app.delete("/push/subscriptions")
def delete_push_subscription(
    push_request: PushDeviceRequest,
    request: Request
):
    identity = require_role(request, "admin", "operator", "viewer")
    camera_id = scoped_camera_id(request, push_request.camera_id)
    require_camera(camera_id)
    deleted = notification_service.repository.delete_push(
        identity["user_id"],
        camera_id,
        push_request.device_id
    )

    if deleted:
        record_audit(
            identity,
            "notification.push_disabled",
            "push_subscription",
            push_request.device_id,
            camera_id=camera_id,
            details={"device_id": push_request.device_id}
        )

    return {"deleted": deleted}


@app.post("/push/test")
def test_push_notification(
    push_request: PushDeviceRequest,
    request: Request
):
    identity = require_role(request, "admin", "operator", "viewer")
    camera_id = scoped_camera_id(request, push_request.camera_id)
    stream = require_camera(camera_id)

    try:
        notification_service.send_push_test(
            identity["user_id"],
            camera_id,
            push_request.device_id,
            stream.camera_name
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except NotificationProviderError as error:
        if error.invalid_destination:
            subscription = (
                notification_service.repository.get_push_subscription(
                    identity["user_id"],
                    camera_id,
                    push_request.device_id
                )
            )

            if subscription is not None:
                notification_service.repository.deactivate_push_target(
                    subscription["registration_target"],
                    error
                )

        raise HTTPException(status_code=502, detail=str(error))
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Không thể kết nối Firebase Push."
        )

    return {"sent": True, "channel": "push"}


@app.get("/service-worker.js")
def service_worker():
    source = (STATIC_DIR / "service-worker.js").read_text(
        encoding="utf-8"
    )
    firebase_configuration = firebase_auth_service.configuration()
    firebase_client = firebase_configuration.get("client", {})
    sdk_version = firebase_configuration.get(
        "sdk_version",
        AppSettings.FIREBASE_WEB_SDK_VERSION
    )

    if (
        firebase_configuration.get("enabled")
        and firebase_client
        and str(sdk_version).replace(".", "").isdigit()
    ):
        firebase_json = json.dumps(
            firebase_client,
            ensure_ascii=True,
            separators=(",", ":")
        )
        source += f"""

importScripts(
  "https://www.gstatic.com/firebasejs/{sdk_version}/firebase-app-compat.js"
);
importScripts(
  "https://www.gstatic.com/firebasejs/{sdk_version}/firebase-messaging-compat.js"
);
firebase.initializeApp({firebase_json});
const firebaseMessaging = firebase.messaging();
firebaseMessaging.onBackgroundMessage(payload => {{
  const data = payload.data || payload.notification || {{}};
  return showSecurityNotification(data);
}});
"""

    return Response(
        content=source,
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
    request: Request,
    limit: int = Query(default=10, ge=1, le=100),
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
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
            "camera_id": row[8],
            "review_status": row[9] or "new",
            "reviewed_by_username": row[10],
            "reviewed_at": row[11],
            "review_note": row[12]
        }
        for row in rows
    ]


@app.patch("/alerts/{alert_id}/review")
def review_alert(
    alert_id: int,
    alert_review: AlertReviewRequest,
    request: Request
):
    identity = require_role(request, "admin", "operator")
    alert = alert_repository.get_by_id(alert_id)

    if alert is None:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy cảnh báo."
        )

    scoped_camera_id(request, alert["camera_id"])
    review_status = alert_review.review_status.strip().lower()

    try:
        updated_alert = alert_repository.update_review(
            alert_id,
            review_status,
            identity,
            alert_review.note
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    record_audit(
        identity,
        "alert.reviewed",
        "alert",
        alert_id,
        camera_id=alert["camera_id"],
        details={
            "review_status": review_status,
            "note": str(alert_review.note or "").strip()
        }
    )

    return {
        "updated": True,
        "alert": {
            "id": updated_alert["id"],
            "camera_id": updated_alert["camera_id"],
            "review_status": updated_alert["review_status"],
            "reviewed_by_username": (
                updated_alert["reviewed_by_username"]
            ),
            "reviewed_at": updated_alert["reviewed_at"],
            "review_note": updated_alert["review_note"]
        }
    }


@app.get("/analytics/risk-summary")
def risk_summary(
    request: Request,
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    rows = report_repository.count_by_risk(camera_id)

    result = {
        "HIGH": 0,
        "MEDIUM": 0,
        "LOW": 0
    }

    for risk, count in rows:
        result[risk] = count

    return result


@app.get("/analytics/ai-quality")
def ai_quality(
    request: Request,
    camera_id: str | None = None,
    days: int = Query(default=30, ge=1, le=365)
):
    camera_id = scoped_camera_id(request, camera_id)
    return ai_quality_service.build(camera_id, days)


@app.get("/reports/current")
def current_report(
    request: Request,
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    return incident_report_service.build_from_state(
        RuntimeState.get(camera_id)
    )


@app.post("/reports/save")
def save_report(
    request: Request,
    camera_id: str | None = None
):
    require_role(request, "admin", "operator")
    camera_id = scoped_camera_id(request, camera_id)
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
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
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
def export_report_pdf(report_id: int, request: Request):
    authorize_report(request, report_id)
    row = report_repository.get_by_id(report_id)

    if row is None:
        return {
            "error": "Không tìm thấy báo cáo"
        }

    pdf_path = report_exporter.export_pdf(row)

    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"incident_report_{report_id}.pdf"
    )


@app.get("/reports/{report_id}")
def get_report(report_id: int, request: Request):
    authorize_report(request, report_id)
    row = report_repository.get_by_id(report_id)

    if row is None:
        return {
            "error": "Không tìm thấy báo cáo"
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
def ask_assistant(request: AskRequest, http_request: Request):
    request.camera_id = scoped_camera_id(
        http_request,
        request.camera_id
    )
    memory_scope = assistant_memory_scope(
        http_request,
        request.camera_id
    )
    memory = conversation_memory.get_recent(memory_scope)

    context = assistant_context.build(
        RuntimeState.get(request.camera_id),
        memory
    )

    answer = run_ai_generation(
        lambda: investigation_assistant.answer(
            request.question,
            context
        )
    )

    conversation_memory.add(
        memory_scope,
        request.question,
        answer
    )

    return {
        "question": request.question,
        "answer": answer,
        "memory_count": len(
            conversation_memory.get_recent(memory_scope)
        )
    }


@app.post("/assistant/clear-memory")
def clear_assistant_memory(
    request: Request,
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    memory_scope = assistant_memory_scope(request, camera_id)
    conversation_memory.clear(memory_scope)

    return {
        "status": "cleared"
    }


@app.get("/assistant/session-summary")
def assistant_session_summary(
    request: Request,
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    memory_scope = assistant_memory_scope(request, camera_id)
    return session_summary_service.build_summary(
        RuntimeState.get(camera_id),
        conversation_memory.get_recent(memory_scope)
    )


@app.get("/assistant/session-summary/ai")
def assistant_session_summary_ai(
    request: Request,
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    memory_scope = assistant_memory_scope(request, camera_id)
    summary_data = session_summary_service.build_summary(
        RuntimeState.get(camera_id),
        conversation_memory.get_recent(memory_scope)
    )

    if "error" in summary_data:
        return summary_data

    prompt = session_summary_service.build_prompt(summary_data)

    answer = run_ai_generation(
        lambda: investigation_assistant.llm_client.generate(
            prompt,
            LLMMode.MEDIUM
        )
    )

    return {
        "summary": answer,
        "data": summary_data
    }


@app.get("/assistant/investigate-report/{report_id}")
def investigate_report(report_id: int, request: Request):
    authorize_report(request, report_id)
    row = report_repository.get_by_id(report_id)

    if row is None:
        return {
            "error": "Không tìm thấy báo cáo"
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

    answer = run_ai_generation(
        lambda: investigation_assistant.llm_client.generate(
            prompt,
            LLMMode.LONG
        )
    )

    return {
        "report_id": report_id,
        "investigation": answer
    }


@app.get("/assistant/explain-risk")
def explain_risk(
    request: Request,
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    prompt = risk_explainer.build_prompt(
        RuntimeState.get(camera_id)
    )

    if prompt is None:
        return {
            "error": "Chưa có dữ liệu giám sát an ninh."
        }

    answer = run_ai_generation(
        lambda: investigation_assistant.llm_client.generate(
            prompt,
            LLMMode.MEDIUM
        )
    )

    return {
        "explanation": answer
    }


@app.get("/assistant/timeline-narrative")
def timeline_narrative(
    request: Request,
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    prompt = timeline_narrator.build_prompt(
        RuntimeState.get(camera_id)
    )

    if prompt is None:
        return {
            "error": "Chưa có dữ liệu giám sát an ninh."
        }

    answer = run_ai_generation(
        lambda: investigation_assistant.llm_client.generate(
            prompt,
            LLMMode.MEDIUM
        )
    )

    return {
        "narrative": answer
    }


@app.get("/assistant/search-incidents")
def search_incidents(
    request: Request,
    risk: str = "HIGH",
    limit: int = Query(default=10, ge=1, le=100),
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    risk = risk.upper()

    if risk not in {"HIGH", "MEDIUM", "LOW"}:
        raise HTTPException(
            status_code=400,
            detail="Mức rủi ro không hợp lệ."
        )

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
def daily_report(
    request: Request,
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    rows = report_repository.get_all_latest(50, camera_id)

    if not rows:
        return {
            "error": "No reports available."
        }

    prompt = daily_report_service.build_prompt(rows)

    answer = run_ai_generation(
        lambda: investigation_assistant.llm_client.generate(
            prompt,
            LLMMode.LONG
        )
    )

    return {
        "report": answer,
        "count": len(rows)
    }


@app.get("/assistant/daily-report/pdf")
def daily_report_pdf(
    request: Request,
    camera_id: str | None = None
):
    camera_id = scoped_camera_id(request, camera_id)
    rows = report_repository.get_all_latest(50, camera_id)

    if not rows:
        return {
            "error": "No reports available."
        }

    prompt = daily_report_service.build_prompt(rows)

    answer = run_ai_generation(
        lambda: investigation_assistant.llm_client.generate(
            prompt,
            LLMMode.LONG
        )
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

    if identity is None or identity["must_change_password"]:
        await websocket.close(code=1008)
        return

    camera_ids = (
        ["*"]
        if identity["role"] == "admin"
        else identity["camera_ids"]
    )
    await ws_manager.connect(websocket, camera_ids)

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
