"""Ephemeral, sample-only public demonstration. Never connects to the local/live DB."""
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .api import create_app
from .storage import RunError, RunStore

COOKIE = "siazar_demo"
API_PATH = "/api/v1/runs"


class DemoStore(RunStore):
    def __init__(self, path):
        super().__init__(path)
        self.lock = Lock()

    def create(self, currency, sample):
        if not sample:
            raise RunError(403, "Public demo accepts only fictional sample data.")
        with self.lock:
            if self.list_runs(1, 1)["total"] >= 5:
                raise RunError(429, "Five-run demo limit reached. Delete a run to continue.")
            return super().create(currency, sample)

    def upload(self, *args, **kwargs):
        raise RunError(403, "File uploads are disabled in the public demo.")


@dataclass
class Session:
    app: Any
    directory: TemporaryDirectory
    expires: float
    window: float
    requests: int = 0
    active: int = 0


class PublicDemo:
    """One-worker service; visitor data is deliberately temporary and bounded."""

    def __init__(self, ttl=3600, capacity=64, requests_per_minute=120, clock=monotonic):
        self.ttl = ttl
        self.capacity = capacity
        self.rate = requests_per_minute
        self.clock = clock
        self.sessions = {}
        self.lock = Lock()

    def close(self):
        with self.lock:
            for session in self.sessions.values():
                session.directory.cleanup()
            self.sessions.clear()

    async def __call__(self, scope, receive, send):
        async def reject(message, status):
            await JSONResponse({"message": message}, status_code=status,
                               headers={"Cache-Control": "no-store"})(scope, receive, send)

        request = Request(scope)
        path = scope.get("path", "")
        # Mount preserves path in Starlette. No unrestricted endpoints or docs.
        if not (path == API_PATH or path.startswith(API_PATH + "/")):
            return await reject("Not found.", 404)
        if "/files/" in path:
            return await reject("File uploads are disabled. Try sample data.", 403)
        if request.method not in {"GET", "POST", "PUT", "DELETE"}:
            return await reject("Method not allowed.", 405)
        # Browsers can mutate only same-origin. Non-browser test clients may omit Origin.
        origin = request.headers.get("origin")
        if origin and origin not in {str(request.base_url).rstrip("/"), "https://" + request.headers.get("host", "")}:
            return await reject("Cross-origin requests are not allowed.", 403)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return await reject("Cross-site requests are not allowed.", 403)
        # Bound all request bodies, including malformed or chunked input.
        messages = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            size += len(message.get("body", b""))
            if size > 32768:
                return await reject("Demo request too large.", 413)
            messages.append(message)
            if not message.get("more_body", False):
                break

        token = request.cookies.get(COOKIE, "")
        now = self.clock()
        new = False
        rejection = None
        with self.lock:
            for key, existing in list(self.sessions.items()):
                if existing.expires <= now and not existing.active:
                    existing.directory.cleanup()
                    del self.sessions[key]
            session = self.sessions.get(token)
            if session is not None and session.expires <= now:
                session = None
            if session is None:
                if len(self.sessions) >= self.capacity:
                    rejection = ("Demo is busy. Try again later.", 503)
                else:
                    token = token_urlsafe(32)
                    directory = TemporaryDirectory(prefix="siazar-demo-")
                    store = DemoStore(Path(directory.name) / "session.sqlite3")
                    store.initialize()
                    session = Session(create_app(store=store), directory,
                                      now + self.ttl, now)
                    self.sessions[token] = session
                    new = True
            if session is not None:
                if now >= session.window + 60:
                    session.window, session.requests = now, 0
                if session.requests >= self.rate or session.active >= 4:
                    rejection = ("Too many demo requests. Try again shortly.", 429)
                else:
                    session.requests += 1
                    session.active += 1
        if rejection:
            return await reject(*rejection)

        async def replay():
            return messages.pop(0) if messages else await receive()

        async def send_private(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"cache-control", b"no-store"))
                if new:
                    headers.append((b"set-cookie",
                        f"{COOKIE}={token}; Path=/api/v1; Max-Age={self.ttl}; Secure; HttpOnly; SameSite=Strict".encode()))
                message = {**message, "headers": headers}
            await send(message)

        try:
            # API instance is built with /api/v1 paths already; strip Mount root only.
            await session.app({**scope, "root_path": ""}, replay, send_private)
        finally:
            with self.lock:
                session.active -= 1


def make_public_demo(*, static_dir=None, **options):
    demo = PublicDemo(**options)
    async def health(_request):
        return JSONResponse({"status": "ok"})
    routes = [
        Route("/health", health),
        Mount("/api/v1", app=demo),
    ]
    if static_dir is not None:
        routes.append(Mount("/", app=StaticFiles(directory=static_dir, html=True)))
    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            demo.close()
    app = Starlette(routes=routes, lifespan=lifespan)
    return app


def create_public_app():
    return make_public_demo(static_dir=Path(__file__).resolve().parents[1] / "frontend" / "dist")
