import sys
import unittest
from pathlib import Path

import httpx
from fastapi import FastAPI


AI_ROOT = Path(__file__).resolve().parents[1] / "ai"
sys.path.insert(0, str(AI_ROOT))

from security.http_protection import (
    RequestProtectionMiddleware,
    SlidingWindowRateLimiter,
    client_ip_from_scope
)
from security.input_validation import clean_multiline, clean_single_line


class _SecuritySettings:
    API_RATE_LIMIT_REQUESTS = 100
    API_RATE_LIMIT_WINDOW_SECONDS = 60
    API_RATE_LIMIT_MAX_KEYS = 1000
    AUTH_RATE_LIMIT_ATTEMPTS = 5
    AUTH_RATE_LIMIT_WINDOW_SECONDS = 900
    MAX_REQUEST_BODY_BYTES = 128
    AUTH_MAX_REQUEST_BODY_BYTES = 96
    TRUST_PROXY_HEADERS = False
    SECURITY_ALLOWED_ORIGINS = []
    ENVIRONMENT = "production"


def protected_app(settings=_SecuritySettings):
    app = FastAPI()

    @app.get("/health")
    async def health():
        return {"ok": True}

    @app.api_route(
        "/media/webrtc/camera",
        methods=["GET", "POST"]
    )
    async def media():
        return {"ok": True}

    @app.post("/echo")
    async def echo(payload: dict):
        return payload

    @app.post("/auth/login")
    async def login(payload: dict):
        return {"accepted": bool(payload)}

    app.add_middleware(
        RequestProtectionMiddleware,
        settings=settings
    )
    return app


class APISecurityTests(unittest.IsolatedAsyncioTestCase):

    async def test_global_rate_limit_covers_public_endpoints(self):
        class Settings(_SecuritySettings):
            API_RATE_LIMIT_REQUESTS = 2

        transport = httpx.ASGITransport(app=protected_app(Settings))

        async with httpx.AsyncClient(
            transport=transport,
            base_url="https://test"
        ) as client:
            self.assertEqual((await client.get("/health")).status_code, 200)
            self.assertEqual((await client.get("/health")).status_code, 200)
            response = await client.get("/health")

        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)
        self.assertEqual(response.headers["X-Rate-Limit-Remaining"], "0")

    async def test_authentication_is_limited_to_five_attempts(self):
        transport = httpx.ASGITransport(app=protected_app())

        async with httpx.AsyncClient(
            transport=transport,
            base_url="https://test"
        ) as client:
            for _ in range(5):
                response = await client.post(
                    "/auth/login",
                    json={"username": "user", "password": "password"}
                )
                self.assertEqual(response.status_code, 200, response.text)

            response = await client.post(
                "/auth/login",
                json={"username": "user", "password": "password"}
            )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["Retry-After"], "900")

    async def test_declared_and_chunked_oversized_bodies_are_rejected(self):
        transport = httpx.ASGITransport(app=protected_app())

        async def large_body():
            yield b'{"value":"'
            yield b"x" * 150
            yield b'"}'

        async with httpx.AsyncClient(
            transport=transport,
            base_url="https://test"
        ) as client:
            declared = await client.post(
                "/echo",
                content=b"x" * 129,
                headers={"Content-Type": "application/json"}
            )
            chunked = await client.post(
                "/echo",
                content=large_body(),
                headers={"Content-Type": "application/json"}
            )

        self.assertEqual(declared.status_code, 413)
        self.assertEqual(chunked.status_code, 413)

    async def test_wrong_content_type_and_cross_origin_mutation_are_rejected(self):
        transport = httpx.ASGITransport(app=protected_app())

        async with httpx.AsyncClient(
            transport=transport,
            base_url="https://test"
        ) as client:
            wrong_type = await client.post(
                "/echo",
                content='{"value": 1}',
                headers={"Content-Type": "text/plain"}
            )
            wrong_origin = await client.post(
                "/echo",
                json={"value": 1},
                headers={"Origin": "https://attacker.example"}
            )
            same_origin = await client.post(
                "/echo",
                json={"value": 1},
                headers={"Origin": "https://test"}
            )

        self.assertEqual(wrong_type.status_code, 415)
        self.assertEqual(wrong_origin.status_code, 403)
        self.assertEqual(same_origin.status_code, 200)

    async def test_security_headers_are_added(self):
        transport = httpx.ASGITransport(app=protected_app())

        async with httpx.AsyncClient(
            transport=transport,
            base_url="https://test"
        ) as client:
            response = await client.get("/health")

        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(
            response.headers["X-Content-Type-Options"],
            "nosniff"
        )
        self.assertIn("max-age=31536000", response.headers["Strict-Transport-Security"])
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])

    async def test_media_can_only_be_embedded_by_same_origin(self):
        transport = httpx.ASGITransport(app=protected_app())

        async with httpx.AsyncClient(
            transport=transport,
            base_url="https://test"
        ) as client:
            response = await client.get("/media/webrtc/camera")

        self.assertEqual(response.headers["X-Frame-Options"], "SAMEORIGIN")
        self.assertIn(
            "frame-ancestors 'self'",
            response.headers["Content-Security-Policy"]
        )

    async def test_media_accepts_webrtc_sdp_payload(self):
        transport = httpx.ASGITransport(app=protected_app())

        async with httpx.AsyncClient(
            transport=transport,
            base_url="https://test"
        ) as client:
            response = await client.post(
                "/media/webrtc/camera",
                content="v=0\r\n",
                headers={"Content-Type": "application/sdp"}
            )

        self.assertEqual(response.status_code, 200)

    def test_sliding_window_and_proxy_ip_are_bounded(self):
        limiter = SlidingWindowRateLimiter(max_keys=100)
        self.assertTrue(limiter.consume("client", 1, 10, now=0).allowed)
        blocked = limiter.consume("client", 1, 10, now=1)
        self.assertFalse(blocked.allowed)
        self.assertEqual(blocked.retry_after, 9)
        self.assertTrue(limiter.consume("client", 1, 10, now=10).allowed)

        scope = {
            "client": ("127.0.0.1", 5000),
            "headers": [
                (b"cf-connecting-ip", b"203.0.113.10"),
                (b"x-forwarded-for", b"198.51.100.7")
            ]
        }
        self.assertEqual(client_ip_from_scope(scope, False), "127.0.0.1")
        self.assertEqual(client_ip_from_scope(scope, True), "203.0.113.10")

    def test_text_validation_normalizes_and_rejects_controls(self):
        self.assertEqual(clean_single_line("  Camera A  "), "Camera A")
        self.assertEqual(clean_multiline("Dòng 1\nDòng 2"), "Dòng 1\nDòng 2")

        with self.assertRaises(ValueError):
            clean_single_line("camera\x00name")

        with self.assertRaises(ValueError):
            clean_single_line("camera\u202ename")


if __name__ == "__main__":
    unittest.main()
