"""The public Stocl site exposes market data and performs no private operations."""

from contextlib import asynccontextmanager
from pathlib import Path
import os

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

import market
from hosting import browser_security_headers, load_public_hosting
from market_routes import add_market_routes


ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"


def create_app(data_directory=None):
    hosting = load_public_hosting()
    cache_directory = data_directory or os.environ.get("STOCL_DATA_DIR") or ROOT / ".stocl"

    @asynccontextmanager
    async def lifespan(app):
        directory = Path(cache_directory)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        market.configure_listing_cache(directory)
        yield

    app = FastAPI(title="Stocl 行情", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(GZipMiddleware, minimum_size=1500)

    @app.middleware("http")
    async def protect_http(request: Request, call_next):
        response = await call_next(request)
        site_origin = hosting.public_origin or f"{request.url.scheme}://{request.url.netloc}"
        response.headers.update(browser_security_headers(site_origin))
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(hosting.allowed_hosts))
    add_market_routes(app, hosting, stream_limit=24)

    @app.get("/healthz")
    def health():
        return {"ok": True, "mode": "public"}

    @app.get("/", response_class=HTMLResponse)
    def index():
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        meta = '<meta name="stocl-public" content="true">'
        if hosting.codespace_tunnel:
            meta += f'<meta name="stocl-request-token" content="{hosting.codespace_request_token}">'
        return HTMLResponse(html.replace("</head>", f"{meta}</head>", 1), headers={"Cache-Control": "no-store"})

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
