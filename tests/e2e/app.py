import asyncio
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket
from fastapi.responses import FileResponse


PROJECT_ROOT = Path(__file__).resolve().parents[2]
STATIC_DIR = PROJECT_ROOT / "ai" / "api" / "static"
app = FastAPI()

USERS = {
    "admin": {
        "user_id": 1,
        "display_name": "Quản trị viên",
        "role": "admin",
        "camera_ids": ["*"]
    },
    "operator": {
        "user_id": 2,
        "display_name": "Nhân viên vận hành",
        "role": "operator",
        "camera_ids": ["camera-a"]
    },
    "viewer": {
        "user_id": 3,
        "display_name": "Người xem thử nghiệm",
        "role": "viewer",
        "camera_ids": ["camera-a"]
    }
}
zones = []
subscriptions = {}
push_subscriptions = {}
calibration = {}
missed_incidents = []


def identity(request):
    username = request.cookies.get("e2e_user")
    user = USERS.get(username)

    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")

    return {
        "authenticated": True,
        "auth_enabled": True,
        "username": username,
        "email": None,
        "phone_number": None,
        "auth_provider": "password",
        "must_change_password": False,
        **user
    }


@app.get("/dashboard")
def dashboard():
    return FileResponse(STATIC_DIR / "dashboard.html")


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(STATIC_DIR / "manifest.webmanifest")


@app.get("/service-worker.js")
def service_worker():
    return FileResponse(STATIC_DIR / "service-worker.js")


@app.get("/app-icon.svg")
def icon():
    return FileResponse(STATIC_DIR / "app-icon.svg")


@app.post("/e2e/reset")
def reset_state(response: Response):
    zones.clear()
    subscriptions.clear()
    push_subscriptions.clear()
    calibration.clear()
    missed_incidents.clear()
    response.delete_cookie("e2e_user")
    return {"reset": True}


@app.get("/auth/config")
def auth_config():
    return {
        "enabled": True,
        "setup_required": False,
        "registration_enabled": True,
        "registration_code_required": False,
        "firebase": {"enabled": False}
    }


@app.post("/auth/login")
async def login(request: Request, response: Response):
    payload = await request.json()
    username = payload.get("username")

    if username not in USERS or payload.get("password") != "123456":
        raise HTTPException(status_code=401, detail="Invalid credentials.")

    response.set_cookie("e2e_user", username, httponly=True)
    return identity(_RequestWithUser(username))


@app.get("/auth/me")
def auth_me(request: Request):
    return identity(request)


@app.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie("e2e_user")
    return {"authenticated": False}


@app.get("/cameras")
def cameras(request: Request):
    identity(request)
    camera = {
        "camera_id": "camera-a",
        "status": "running",
        "running": True,
        "camera": {
            "name": "Camera kiểm thử",
            "source": "synthetic",
            "connected": True
        }
    }
    return {
        "status": "running",
        "camera_count": 1,
        "running_count": 1,
        "offline_count": 0,
        "default_camera_id": "camera-a",
        "cameras": [camera]
    }


@app.get("/cameras/{camera_id}/calibration")
def get_calibration(camera_id: str, request: Request):
    identity(request)
    thresholds = {
        "confidence": 0.6,
        "running_speed_threshold": 100,
        "standing_duration_seconds": 30,
        "loitering_seconds": 15,
        "fall_aspect_ratio_threshold": 1.1,
        "fall_vertical_speed_threshold": 0.22,
        "fall_confirmation_seconds": 0.4,
        "lying_duration_seconds": 30,
        "crowd_count_threshold": 4,
        "fight_confirmation_seconds": 1.5,
        "climbing_confirmation_seconds": 1
    }
    thresholds.update(calibration)
    return {
        "camera_id": camera_id,
        "thresholds": thresholds,
        "overrides": calibration,
        "updated_by_username": "admin" if calibration else None,
        "updated_at": time.time() if calibration else None
    }


@app.put("/cameras/{camera_id}/calibration")
async def put_calibration(camera_id: str, request: Request):
    user = identity(request)

    if user["role"] != "admin":
        raise HTTPException(status_code=403)

    payload = await request.json()
    calibration.clear()
    calibration.update(payload.get("thresholds", {}))
    return get_calibration(camera_id, request)


@app.delete("/cameras/{camera_id}/calibration")
def delete_calibration(camera_id: str, request: Request):
    user = identity(request)

    if user["role"] != "admin":
        raise HTTPException(status_code=403)

    calibration.clear()
    return get_calibration(camera_id, request)


@app.get("/cameras/{camera_id}/video_feed")
def video_feed(camera_id: str):
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720">
    <rect width="1280" height="720" fill="#08101f"/>
    <text x="60" y="90" fill="white" font-size="38">SECURITY AI E2E CAMERA</text>
    </svg>"""
    return Response(content=svg, media_type="image/svg+xml")


@app.get("/cameras/{camera_id}/frame.jpg")
def current_frame(camera_id: str):
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720">
    <rect width="1280" height="720" fill="#08101f"/>
    <text x="60" y="90" fill="white" font-size="38">SECURITY AI MOBILE FRAME</text>
    </svg>"""
    return Response(
        content=svg,
        media_type="image/svg+xml",
        headers={"Cache-Control": "no-store"}
    )


@app.get("/cameras/{camera_id}/state")
def camera_state(camera_id: str, request: Request):
    identity(request)
    return {
        "stats": {
            "timestamp": time.time(),
            "active_objects": 1,
            "persons": 1,
            "animals": 0,
            "high_risk": 1,
            "critical_risk": 1,
            "medium_risk": 0,
            "alerts_in_frame": 1,
            "falls": 0,
            "lying_people": 1
        },
        "objects": [
            {
                "tracker_id": 7,
                "object_type": "person",
                "status": "lying_still",
                "confidence": 0.91,
                "duration": 45,
                "avg_speed": 0,
                "risk_level": "critical",
                "in_restricted_zone": False,
                "is_loitering": False,
                "action": "lying_still",
                "action_confidence": 0.94,
                "action_duration": 45,
                "pose_available": True
            }
        ],
        "events": [],
        "risks": [],
        "alerts": [],
        "decisions": [],
        "timeline": [],
        "officer": {
            "risk_level": "CRITICAL",
            "summary": "Phát hiện người nằm bất động",
            "recommendation": (
                "Xác minh ngay tình huống khẩn cấp y tế có thể xảy ra."
            )
        },
        "snapshot_path": None
    }


@app.post("/cameras/{camera_id}/restart")
def restart_camera(camera_id: str, request: Request):
    user = identity(request)

    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Insufficient permissions.")

    return {"restarted": True}


@app.get("/cameras/{camera_id}/zones")
def get_zones(camera_id: str, request: Request):
    identity(request)
    return {"camera_id": camera_id, "zones": zones}


@app.put("/cameras/{camera_id}/zones")
async def put_zones(camera_id: str, request: Request):
    user = identity(request)

    if user["role"] not in {"admin", "operator"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions.")

    payload = await request.json()
    zones[:] = [
        {
            "id": index + 1,
            "camera_id": camera_id,
            "is_active": True,
            "created_by_username": user["username"],
            "updated_at": time.time(),
            **zone
        }
        for index, zone in enumerate(payload.get("zones", []))
    ]
    return {"updated": True, "camera_id": camera_id, "zones": zones}


@app.get("/notifications/subscriptions")
def get_subscriptions(camera_id: str, request: Request):
    user = identity(request)
    key_prefix = (user["username"], camera_id)
    return {
        "camera_id": camera_id,
        "channels": {
            channel: {"configured": True, "enabled": True}
            for channel in ("telegram", "zalo")
        },
        "subscriptions": [
            value
            for key, value in subscriptions.items()
            if key[:2] == key_prefix
        ],
        "deliveries": []
    }


@app.put("/notifications/subscriptions")
async def put_subscription(request: Request):
    user = identity(request)
    payload = await request.json()
    key = (user["username"], payload["camera_id"], payload["channel"])
    subscription = {
        "id": len(subscriptions) + 1,
        "user_id": user["user_id"],
        **payload
    }
    subscriptions[key] = subscription
    return {"updated": True, "subscription": subscription}


@app.post("/notifications/test")
def notification_test(request: Request):
    identity(request)
    return {"sent": True}


@app.get("/push/config")
def push_config(request: Request):
    identity(request)
    return {
        "enabled": True,
        "available": False,
        "configured": False,
        "vapid_public_key": "",
        "firebase": {"client": {}, "sdk_version": "12.15.0"},
        "error": "Firebase Push chưa được cấu hình trong E2E."
    }


@app.get("/push/subscriptions")
def get_push_subscriptions(camera_id: str, request: Request):
    user = identity(request)
    return {
        "camera_id": camera_id,
        "subscriptions": [
            value
            for key, value in push_subscriptions.items()
            if key[:2] == (user["username"], camera_id)
        ]
    }


@app.get("/admin/users")
def admin_users(request: Request):
    user = identity(request)

    if user["role"] != "admin":
        raise HTTPException(status_code=403)

    return {
        "users": [
            {
                "username": username,
                "email": None,
                "phone_number": None,
                "auth_provider": "password",
                "is_active": True,
                "must_change_password": False,
                **details
            }
            for username, details in USERS.items()
        ]
    }


@app.get("/admin/audit-logs")
def audit_logs(request: Request):
    user = identity(request)

    if user["role"] != "admin":
        raise HTTPException(status_code=403)

    return {"logs": []}


@app.get("/alerts/latest")
def alerts(request: Request):
    identity(request)
    return []


@app.get("/reports/latest")
def reports(request: Request):
    identity(request)
    return []


@app.get("/analytics/risk-summary")
def analytics(request: Request):
    identity(request)
    return {"HIGH": 0, "MEDIUM": 0, "LOW": 0}


@app.get("/analytics/ai-quality")
def ai_quality(request: Request):
    identity(request)
    missed = len(missed_incidents)
    return {
        "status": "insufficient_data",
        "summary": {
            "alerts": 0,
            "reviewed": 0,
            "labeled": 0,
            "pending_review": 0,
            "confirmed": 0,
            "false_positive": 0,
            "missed": missed,
            "precision_proxy": None,
            "recall_proxy": None,
            "f1_proxy": None,
            "review_coverage": None,
            "false_positive_rate": None,
            "false_positives_per_hour": 0
        },
        "by_event_type": [],
        "note": "E2E fixture"
    }


@app.post("/alerts/missed")
async def create_missed(request: Request):
    user = identity(request)

    if user["role"] not in {"admin", "operator"}:
        raise HTTPException(status_code=403)

    missed_incidents.append(await request.json())
    return {"created": True}


@app.get("/admin/operations")
def operations(request: Request):
    user = identity(request)

    if user["role"] != "admin":
        raise HTTPException(status_code=403)

    return {
        "cameras": {
            "running_count": 1,
            "camera_count": 1
        },
        "notifications": {"deliveries": {"queued": 0}},
        "database": {"healthy": True, "latency_ms": 1.2},
        "model": {"version": "e2e-model", "name": "e2e-model.pt"}
    }


@app.get("/admin/data-retention")
def data_retention(request: Request):
    user = identity(request)

    if user["role"] != "admin":
        raise HTTPException(status_code=403)

    return {"totals": {"eligible_records": 0, "eligible_files": 0}}


@app.post("/admin/data-retention/run")
def run_data_retention(request: Request):
    user = identity(request)

    if user["role"] != "admin":
        raise HTTPException(status_code=403)

    return {"deleted_records": {}, "deleted_files": {}}


@app.get("/cameras/{camera_id}/recordings/dates")
def recording_dates(camera_id: str, request: Request):
    identity(request)
    return {"dates": []}


@app.get("/cameras/{camera_id}/snapshots")
def snapshots(camera_id: str, request: Request):
    identity(request)
    return {"count": 0, "items": []}


@app.websocket("/ws")
async def websocket(websocket: WebSocket):
    await websocket.accept()

    try:
        while True:
            await asyncio.sleep(1)
    except asyncio.CancelledError:
        return


class _RequestWithUser:

    def __init__(self, username):
        self.cookies = {"e2e_user": username}
