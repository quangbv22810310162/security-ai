import ipaddress
import json
import threading
import time
from collections import deque
from dataclasses import dataclass
from urllib.parse import urlsplit


AUTH_RATE_LIMIT_PATHS = {
    "/auth/change-password",
    "/auth/firebase-session",
    "/auth/login",
    "/auth/register"
}
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int


class SlidingWindowRateLimiter:

    def __init__(self, max_keys=20000):
        self.max_keys = max(100, int(max_keys))
        self.events = {}
        self.last_seen = {}
        self.lock = threading.Lock()

    def consume(self, key, limit, window_seconds, now=None):
        limit = max(1, int(limit))
        window_seconds = max(1, int(window_seconds))
        now = time.monotonic() if now is None else float(now)
        cutoff = now - window_seconds

        with self.lock:
            events = self.events.setdefault(str(key), deque())

            while events and events[0] <= cutoff:
                events.popleft()

            self.last_seen[str(key)] = now

            if len(events) >= limit:
                retry_after = max(
                    1,
                    int(events[0] + window_seconds - now + 0.999)
                )
                decision = RateLimitDecision(
                    allowed=False,
                    limit=limit,
                    remaining=0,
                    retry_after=retry_after
                )
            else:
                events.append(now)
                decision = RateLimitDecision(
                    allowed=True,
                    limit=limit,
                    remaining=max(0, limit - len(events)),
                    retry_after=window_seconds
                )

            if len(self.events) > self.max_keys:
                self._evict_oldest_keys()

            return decision

    def clear(self):
        with self.lock:
            self.events.clear()
            self.last_seen.clear()

    def _evict_oldest_keys(self):
        remove_count = max(1, len(self.events) - self.max_keys)
        oldest = sorted(
            self.last_seen,
            key=self.last_seen.get
        )[:remove_count]

        for key in oldest:
            self.events.pop(key, None)
            self.last_seen.pop(key, None)


def client_ip_from_scope(scope, trust_proxy_headers=False):
    direct_client = scope.get("client")
    direct_ip = direct_client[0] if direct_client else "unknown"

    if not trust_proxy_headers:
        return _normalized_ip(direct_ip) or "unknown"

    headers = _headers(scope)
    candidates = [
        headers.get("cf-connecting-ip", "").strip(),
        headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    ]

    for candidate in candidates:
        normalized = _normalized_ip(candidate)

        if normalized:
            return normalized

    return _normalized_ip(direct_ip) or "unknown"


class RequestProtectionMiddleware:

    def __init__(self, app, settings):
        self.app = app
        self.settings = settings
        self.limiter = SlidingWindowRateLimiter(
            settings.API_RATE_LIMIT_MAX_KEYS
        )

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "GET").upper()
        headers = _headers(scope)
        client_ip = client_ip_from_scope(
            scope,
            self.settings.TRUST_PROXY_HEADERS
        )
        decision = self.limiter.consume(
            f"api:{client_ip}",
            self.settings.API_RATE_LIMIT_REQUESTS,
            self.settings.API_RATE_LIMIT_WINDOW_SECONDS
        )

        if not decision.allowed:
            await self._send_error(
                send,
                429,
                "Bạn gửi quá nhiều yêu cầu. Vui lòng thử lại sau.",
                decision
            )
            return

        if path in AUTH_RATE_LIMIT_PATHS:
            auth_decision = self.limiter.consume(
                f"auth:{client_ip}:{path}",
                self.settings.AUTH_RATE_LIMIT_ATTEMPTS,
                self.settings.AUTH_RATE_LIMIT_WINDOW_SECONDS
            )

            if not auth_decision.allowed:
                await self._send_error(
                    send,
                    429,
                    "Đã vượt quá 5 lần thử xác thực. Vui lòng thử lại sau.",
                    auth_decision
                )
                return

            decision = auth_decision

        origin_error = self._origin_error(method, headers)

        if origin_error:
            await self._send_error(send, 403, origin_error, decision)
            return

        body_limit = (
            self.settings.AUTH_MAX_REQUEST_BODY_BYTES
            if path in AUTH_RATE_LIMIT_PATHS
            else self.settings.MAX_REQUEST_BODY_BYTES
        )
        content_length = headers.get("content-length")

        if content_length:
            try:
                declared_length = int(content_length)
            except ValueError:
                await self._send_error(
                    send,
                    400,
                    "Content-Length không hợp lệ.",
                    decision
                )
                return

            if declared_length < 0:
                await self._send_error(
                    send,
                    400,
                    "Content-Length không hợp lệ.",
                    decision
                )
                return

            if declared_length > body_limit:
                await self._send_error(
                    send,
                    413,
                    "Dữ liệu gửi lên vượt quá giới hạn cho phép.",
                    decision
                )
                return

        messages, body_size, disconnected = await self._read_body(
            receive,
            body_limit
        )

        if disconnected:
            return

        if messages is None:
            await self._send_error(
                send,
                413,
                "Dữ liệu gửi lên vượt quá giới hạn cho phép.",
                decision
            )
            return

        if (
            body_size
            and method in UNSAFE_METHODS
            and not path.startswith("/__/auth/")
            and not path.startswith("/media/")
            and not _is_json_content_type(headers.get("content-type", ""))
        ):
            await self._send_error(
                send,
                415,
                "Endpoint này chỉ chấp nhận dữ liệu JSON.",
                decision
            )
            return

        message_index = 0

        async def replay_receive():
            nonlocal message_index

            if message_index < len(messages):
                message = messages[message_index]
                message_index += 1
                return message

            return {
                "type": "http.request",
                "body": b"",
                "more_body": False
            }

        async def protected_send(message):
            if message["type"] == "http.response.start":
                response_headers = list(message.get("headers", []))
                response_headers.extend(
                    self._response_headers(path, decision)
                )
                message["headers"] = response_headers

            await send(message)

        await self.app(scope, replay_receive, protected_send)

    async def _read_body(self, receive, body_limit):
        messages = []
        total = 0

        while True:
            message = await receive()

            if message["type"] == "http.disconnect":
                return messages, total, True

            messages.append(message)

            if message["type"] != "http.request":
                continue

            total += len(message.get("body", b""))

            if total > body_limit:
                return None, total, False

            if not message.get("more_body", False):
                return messages, total, False

    def _origin_error(self, method, headers):
        if method not in UNSAFE_METHODS:
            return None

        origin = headers.get("origin", "").strip()

        if not origin:
            return None

        if origin == "null":
            return "Nguồn gửi yêu cầu không được phép."

        parsed = urlsplit(origin)
        origin_host = parsed.netloc.lower()
        request_host = headers.get("host", "").lower()
        allowed_origins = {
            value.lower().rstrip("/")
            for value in self.settings.SECURITY_ALLOWED_ORIGINS
        }

        if (
            origin_host != request_host
            and origin.lower().rstrip("/") not in allowed_origins
        ):
            return "Nguồn gửi yêu cầu không được phép."

        return None

    def _response_headers(self, path, decision):
        embeds_same_origin_media = path.startswith("/media/")
        headers = [
            (b"x-content-type-options", b"nosniff"),
            (
                b"x-frame-options",
                b"SAMEORIGIN" if embeds_same_origin_media else b"DENY"
            ),
            (b"referrer-policy", b"same-origin"),
            (
                b"permissions-policy",
                b"camera=(), microphone=(), geolocation=()"
            ),
            (
                b"content-security-policy",
                (
                    b"frame-ancestors 'self'; base-uri 'self'; "
                    b"object-src 'none'"
                    if embeds_same_origin_media
                    else b"frame-ancestors 'none'; base-uri 'self'; "
                    b"object-src 'none'"
                )
            ),
            (b"cross-origin-resource-policy", b"same-origin"),
            (b"x-rate-limit-limit", str(decision.limit).encode("ascii")),
            (
                b"x-rate-limit-remaining",
                str(decision.remaining).encode("ascii")
            )
        ]

        if self.settings.ENVIRONMENT == "production":
            headers.append(
                (
                    b"strict-transport-security",
                    b"max-age=31536000; includeSubDomains"
                )
            )

        if path.startswith("/auth/"):
            headers.append((b"cache-control", b"no-store"))

        return headers

    async def _send_error(
        self,
        send,
        status_code,
        detail,
        decision
    ):
        content = json.dumps(
            {"detail": detail},
            ensure_ascii=False
        ).encode("utf-8")
        headers = [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(content)).encode("ascii")),
            *self._response_headers("", decision)
        ]

        if status_code == 429:
            headers.append(
                (b"retry-after", str(decision.retry_after).encode("ascii"))
            )

        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": headers
            }
        )
        await send(
            {
                "type": "http.response.body",
                "body": content,
                "more_body": False
            }
        )


def _headers(scope):
    return {
        key.decode("latin-1").lower(): value.decode("latin-1")
        for key, value in scope.get("headers", [])
    }


def _normalized_ip(value):
    try:
        return str(ipaddress.ip_address(str(value or "").strip()))
    except ValueError:
        return None


def _is_json_content_type(value):
    media_type = str(value or "").split(";", 1)[0].strip().lower()
    return media_type == "application/json" or media_type.endswith("+json")
