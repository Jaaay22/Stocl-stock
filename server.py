"""Stocl, an A-share research and monitoring web app."""

from contextlib import asynccontextmanager
from datetime import date, time, timedelta
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
import asyncio
import logging
import os
import re
import sqlite3
import threading

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

import ai_providers
import market
import strategy
from hosting import CODESPACE_STREAM_PROTOCOL, LOGIN_HTML, load_hosting, read_login_password
from monitor import Monitor, china_now
from storage import Store

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
STOCK_CODE = re.compile(r"\d{6}", re.ASCII)
LOGGER = logging.getLogger(__name__)
RULE_VERSION = "daily-score-v1"


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AIForm(Form):
    provider: str | None = Field(default=None, max_length=24)
    model: str | None = Field(default=None, max_length=128)
    region: str | None = Field(default=None, max_length=16)
    apiKey: str | None = Field(default=None, max_length=512, repr=False)


class SettingsForm(AIForm):
    clearKey: bool = False


class SymbolForm(Form):
    symbol: str = Field(pattern=r"^[0-9]{6}$")


class AlertForm(SymbolForm):
    kind: Literal["above", "below", "change_up", "change_down", "volume"]
    threshold: float = Field(gt=0, le=1_000_000, allow_inf_nan=False)


class AlertToggle(Form):
    enabled: bool


def create_app(data_directory=None):
    hosting = load_hosting()
    store = Store(data_directory or os.environ.get("STOCL_DATA_DIR") or ROOT / ".stocl")
    monitor = Monitor(store)

    def capture_signals(rows, source):
        now = china_now()
        records = []
        for row in rows:
            if row.get("status") != "entry" or not row.get("asOf"):
                continue
            day = date.fromisoformat(row["asOf"])
            next_day = day + timedelta(days=1)
            while next_day.weekday() >= 5:
                next_day += timedelta(days=1)
            if now.date() > next_day or (now.date() == next_day and now.time() >= time(9, 30)):
                continue
            records.append({
                "symbol": row["symbol"], "name": row["name"], "signalDate": day.isoformat(),
                "capturedAt": now.isoformat(timespec="seconds"), "ruleVersion": RULE_VERSION,
                "score": row["score"], "signalPrice": row.get("dailyClose") or row["price"],
                "reasons": row["reasons"], "source": source, "status": "pending",
            })
        if records:
            store.record_signals(records)

    @asynccontextmanager
    async def lifespan(app):
        if hosting.public_origin:
            market.configure_listing_cache(store.directory)
        store.remove_legacy_demo()
        stop = threading.Event()

        def monitor_loop():
            while not stop.is_set():
                try:
                    monitor.check()
                except Exception:
                    LOGGER.exception("Watchlist monitor failed")
                stop.wait(45)

        def snapshot_loop():
            captured = None
            attempt_day, partial_attempts = None, 0
            while not stop.is_set():
                now = china_now()
                day = now.date()
                if day != attempt_day:
                    attempt_day, partial_attempts = day, 0
                if day != captured and now.weekday() < 5 and now.time() >= time(15, 25):
                    try:
                        items, _, _ = store.watchlist()
                        value = strategy.research_snapshot([item["symbol"] for item in items])
                        if value["asOf"] == day.isoformat():
                            capture_signals(value["rows"], value["historySource"])
                            partial_attempts += 1
                            if not value["unavailable"] or partial_attempts >= 3:
                                captured = day
                    except market.MarketError:
                        LOGGER.info("Daily market snapshot is unavailable")
                    except Exception:
                        LOGGER.exception("Daily signal recording failed")
                stop.wait(180)

        threading.Thread(target=monitor_loop, daemon=True, name="stocl-monitor").start()
        threading.Thread(target=snapshot_loop, daemon=True, name="stocl-signals").start()
        try:
            yield
        finally:
            stop.set()

    app = FastAPI(title="Stocl", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(GZipMiddleware, minimum_size=1500)
    app.state.store = store
    app.state.monitor = monitor

    @app.middleware("http")
    async def protect_http(request: Request, call_next):
        path = request.url.path
        site_origin = hosting.public_origin or f"{request.url.scheme}://{request.url.netloc}"
        safe_method = request.method in {"GET", "HEAD", "OPTIONS"}
        if not safe_method and not hosting.allows_origin(
            request.headers.get("origin"), site_origin, request.headers.get("x-stocl-request-token")
        ):
            response = JSONResponse({"detail": "请从 Stocl 网页操作。"}, status_code=403)
        elif path in {"/login", "/healthz"} or hosting.authorized(request.cookies.get(hosting.cookie_name)):
            response = await call_next(request)
        elif request.method in {"GET", "HEAD"} and path == "/":
            response = RedirectResponse("/login", status_code=303)
        else:
            response = JSONResponse({"detail": "请先登录 Stocl。"}, status_code=401)
        if hosting.requires_password or path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        site = urlsplit(site_origin)
        stream_scheme = "wss" if site.scheme == "https" else "ws"
        response.headers["Content-Security-Policy"] = (
            f"default-src 'self'; connect-src 'self' {stream_scheme}://{site.netloc}; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'self'; "
            "img-src 'self' data:; style-src 'self' 'unsafe-inline'"
        )
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(hosting.allowed_hosts))

    @app.get("/healthz")
    def health():
        with store.connection() as db:
            db.execute("SELECT 1").fetchone()
        return {"ok": True}

    if hosting.requires_password:
        @app.get("/login", response_class=HTMLResponse)
        async def login_page(request: Request):
            if hosting.authorized(request.cookies.get(hosting.cookie_name)):
                return RedirectResponse("/", status_code=303)
            return HTMLResponse(LOGIN_HTML)

        @app.post("/login")
        async def login(request: Request):
            try:
                password = await read_login_password(request)
            except ValueError as error:
                return JSONResponse({"detail": str(error)}, status_code=400)
            result = hosting.attempt_login(password, request.client.host if request.client else "")
            if result == "limited":
                return HTMLResponse(LOGIN_HTML.replace("<form", "<p role=\"alert\">请稍后重试。</p><form"),
                                    status_code=429)
            if result == "invalid":
                return HTMLResponse(LOGIN_HTML.replace("<form", "<p role=\"alert\">访问密码有误。</p><form"),
                                    status_code=401)
            response = RedirectResponse("/", status_code=303)
            response.set_cookie(hosting.cookie_name, hosting.issue_session(), **hosting.cookie_options)
            return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return JSONResponse({"detail": "提交的设置或数值格式有误。"}, status_code=422)

    @app.exception_handler(market.MarketError)
    async def market_error(request, error):
        return JSONResponse({"detail": str(error)}, status_code=503)

    @app.exception_handler(ai_providers.ProviderError)
    async def provider_error(request, error):
        return JSONResponse(
            {"detail": error.message}, status_code=getattr(error, "status", None) or 502
        )

    def stock_record(symbol):
        if STOCK_CODE.fullmatch(symbol):
            stock = market.stock(symbol)
            if stock:
                return stock
        raise HTTPException(404, "未找到该 A 股或 ETF 代码。")

    def stock_quote(symbol):
        row = market.quotes([symbol]).get(symbol)
        if not row:
            raise market.MarketError("当前暂无该标的的实时报价。")
        return row

    def settings_payload():
        state, configs = store.settings(), store.get_ai_configs()
        provider = state.get("provider", "openai")
        active = configs.get(provider) or resolve_defaults(provider, configs)
        return {
            "providers": ai_providers.CATALOG,
            "ai": active,
            "savedAI": configs,
            "credentialStorage": "encrypted",
        }

    def resolve_defaults(provider, configs):
        catalog = ai_providers.CATALOG.get(provider)
        if catalog is None:
            raise HTTPException(422, "请选择支持的 AI 厂商。")
        saved = configs.get(provider)
        if saved:
            return saved
        regions = catalog.get("regions") or []
        return {
            "provider": provider, "model": catalog["defaultModel"],
            "region": regions[0]["id"] if regions else "", "hasKey": False,
        }

    def resolve_provider(form, require_key):
        selected = form.provider or store.settings().get("provider", "openai")
        defaults = resolve_defaults(selected, store.get_ai_configs())
        model = form.model if form.model is not None else defaults["model"]
        region = form.region if form.region is not None else defaults["region"]
        new_key = (form.apiKey or "").strip()
        key = new_key or (store.get_secret(selected) if require_key else "")
        if require_key and not key:
            raise HTTPException(400, "请先在设置中填写这个厂商的 API Key。")
        config = ai_providers.validate(selected, model, key or "unused-for-settings", region)
        config["key"] = key
        return config

    @app.get("/api/settings")
    def get_settings():
        return settings_payload()

    @app.put("/api/settings")
    def put_settings(form: SettingsForm):
        change_ai = form.clearKey or any(
            value is not None for value in (form.provider, form.model, form.region, form.apiKey)
        )
        config = resolve_provider(form, require_key=False) if change_ai else None
        store.update_settings(ai=config, clear=form.clearKey)
        return settings_payload()

    @app.post("/api/ai/test")
    def test_provider(form: AIForm):
        config = resolve_provider(form, require_key=True)
        message = ai_providers.ask(config, {}, mode="test")
        return {"ok": True, "message": message}

    @app.post("/api/ai/analyze")
    def analyze(form: SymbolForm):
        config = resolve_provider(AIForm(), require_key=True)
        stock_record(form.symbol)
        detail = strategy.detail(form.symbol)
        stock, bars = detail["stock"], detail["bars"]
        plan, sizing = detail["pricePlan"], detail["positionSizing"]
        if not bars and not detail.get("quote"):
            raise market.MarketError("该标的暂缺可供 AI 解读的行情。")
        context = {
            "quote": detail.get("quote"),
            "dataAsOf": bars[-1]["date"] if bars else None,
            "stock": {key: stock.get(key) for key in (
                "symbol", "name", "sector", "assetType", "exchange", "price", "changePct", "score", "status", "momentum",
                "volatility", "volumeRatio", "reasons",
            )},
            "recentDailyBars": bars[-8:],
            "scoreMeaning": "趋势、动量、波动和成交量共同计算的规则评分，可在股票池内用于排序。",
            "signalMeaning": {"entry": "入场条件触发", "watch": "继续观察", "exit": "退出条件触发"},
            "pricePlan": {key: plan[key] for key in ("status", "reason", "lines", "riskReward")},
            "positionSizing": {key: sizing[key] for key in ("status", "sampleKind", "why")},
        }
        text = ai_providers.ask(config, context)
        return {"text": text, "provider": config["provider"], "model": config["model"]}

    @app.get("/api/screener")
    def get_screener(board: Literal["all", "sh", "sz", "cy", "bj", "etf"] = "all"):
        return strategy.snapshot(board)

    @app.get("/api/stocks/{symbol}")
    def get_stock(symbol: str):
        stock_record(symbol)
        detail = strategy.detail(symbol)
        capture_signals([detail["stock"]], detail["historySource"])
        return detail

    @app.get("/api/stocks/{symbol}/quote")
    def get_quote(symbol: str):
        stock_record(symbol)
        return stock_quote(symbol)

    @app.get("/api/stocks/{symbol}/intraday")
    def get_intraday(symbol: str):
        stock_record(symbol)
        return market.intraday(symbol)

    @app.websocket("/api/stocks/{symbol}/stream")
    async def stream_quote(websocket: WebSocket, symbol: str):
        origin = websocket.headers.get("origin")
        origin_scheme = "https" if websocket.url.scheme == "wss" else "http"
        expected_origin = hosting.public_origin or f"{origin_scheme}://{websocket.url.netloc}"
        session = websocket.cookies.get(hosting.cookie_name)
        protocols = websocket.scope.get("subprotocols", [])
        request_token = (
            protocols[1] if len(protocols) == 2 and protocols[0] == CODESPACE_STREAM_PROTOCOL else None
        )
        if (not hosting.allows_origin(origin, expected_origin, request_token)
                or not hosting.authorized(session)):
            await websocket.close(code=1008)
            return
        try:
            await run_in_threadpool(stock_record, symbol)
        except (HTTPException, market.MarketError):
            await websocket.close(code=1008)
            return
        await websocket.accept(subprotocol=CODESPACE_STREAM_PROTOCOL if hosting.private_codespace else None)
        try:
            while True:
                if not hosting.authorized(session):
                    await websocket.close(code=1008)
                    return
                try:
                    await websocket.send_json(await run_in_threadpool(stock_quote, symbol))
                except market.MarketError as error:
                    await websocket.send_json({"error": str(error)})
                interval = 12 if market.session_state() == "open" else 45
                try:
                    message = await asyncio.wait_for(websocket.receive(), timeout=interval)
                    if message["type"] == "websocket.disconnect":
                        return
                    await websocket.close(code=1003)
                    return
                except TimeoutError:
                    continue
        except (WebSocketDisconnect, OSError):
            return

    @app.get("/api/review")
    def get_review():
        items, _, _ = store.watchlist()
        review = strategy.review([item["symbol"] for item in items])
        rows = store.signals()
        if rows:
            rows = strategy.settle_observations(rows)
            store.save_outcomes(rows)
        return {**review, "forward": rows}

    @app.get("/api/watchlist")
    def get_watchlist():
        return monitor.state()

    @app.post("/api/watchlist")
    def add_to_watchlist(form: SymbolForm):
        stock = stock_record(form.symbol)
        store.add_watch(stock, china_now().isoformat(timespec="seconds"))
        monitor.check(force=True)
        return monitor.state()

    @app.delete("/api/watchlist/{symbol}")
    def remove_from_watchlist(symbol: str):
        store.remove_watch(symbol)
        return monitor.state()

    @app.post("/api/watchlist/check")
    def check_watchlist():
        monitor.check(force=True)
        return monitor.state()

    @app.post("/api/alerts")
    def add_alert(form: AlertForm):
        stock_record(form.symbol)
        if form.kind.startswith("change") and form.threshold > 100:
            raise HTTPException(422, "涨跌幅提醒请填写 0 到 100 之间的百分比。")
        try:
            store.add_alert(form.symbol, form.kind, form.threshold)
        except sqlite3.IntegrityError:
            raise HTTPException(409, "加入自选后即可设置提醒。") from None
        return monitor.state()

    @app.patch("/api/alerts/{alert_id}")
    def toggle_alert(alert_id: int, form: AlertToggle):
        if not store.set_alert(alert_id, form.enabled):
            raise HTTPException(404, "未找到这条提醒。")
        return monitor.state()

    @app.delete("/api/alerts/{alert_id}")
    def remove_alert(alert_id: int):
        if not store.remove_alert(alert_id):
            raise HTTPException(404, "未找到这条提醒。")
        return monitor.state()

    @app.get("/", include_in_schema=False)
    def index():
        if hosting.private_codespace:
            html = (STATIC / "index.html").read_text(encoding="utf-8")
            token = f'<meta name="stocl-request-token" content="{hosting.codespace_request_token}">'
            return HTMLResponse(html.replace("</head>", f"{token}</head>", 1),
                                headers={"Cache-Control": "no-store"})
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
