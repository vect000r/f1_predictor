import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from predictor.settings import Settings

logger = logging.getLogger(__name__)

ASSETS_PREFIX = "/assets"
API_PREFIX = "api"
INDEX_FILE = "index.html"
IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"
REVALIDATE_CACHE_CONTROL = "no-cache"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'"
    ),
}


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
            await send(message)

        await self.app(scope, receive, send_with_security_headers)


class ImmutableStaticFiles(StaticFiles):
    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = IMMUTABLE_CACHE_CONTROL
        return response


def is_api_path(path: str) -> bool:
    return path == API_PREFIX or path.startswith(f"{API_PREFIX}/")


def find_static_file(root: Path, path: str) -> Path | None:
    if not path:
        return None
    candidate = (root / path).resolve()
    if candidate.is_relative_to(root) and candidate.is_file():
        return candidate
    return None


def mount_frontend(app: FastAPI, settings: Settings) -> None:
    if settings.static_dir is None:
        return
    root = settings.static_dir.resolve()
    index = root / INDEX_FILE
    if not index.is_file():
        logger.warning("Frontend not served: %s does not exist", index)
        return

    app.mount(ASSETS_PREFIX, ImmutableStaticFiles(directory=root / "assets"), name="assets")

    async def serve_frontend(path: str):
        if is_api_path(path):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        static_file = find_static_file(root, path)
        if static_file is not None:
            return FileResponse(static_file)
        return FileResponse(index, headers={"Cache-Control": REVALIDATE_CACHE_CONTROL})

    app.add_api_route(
        "/{path:path}", serve_frontend, methods=["GET", "HEAD"], include_in_schema=False
    )
