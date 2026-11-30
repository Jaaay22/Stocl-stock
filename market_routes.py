"""Market routes shared by the private workspace and the read-only site."""

import asyncio
import re
from typing import Literal

from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

import market
import strategy
from hosting import CODESPACE_STREAM_PROTOCOL


STOCK_CODE = re.compile(r"\d{6}", re.ASCII)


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


def add_market_routes(app, hosting, *, capture_signals=None, stream_limit=None):
    streams = asyncio.Semaphore(stream_limit) if stream_limit is not None else None

    @app.exception_handler(market.MarketError)
    async def market_error(request, error):
        return JSONResponse({"detail": str(error)}, status_code=503)

    @app.get("/api/screener")
    def get_screener(board: Literal["all", "sh", "sz", "cy", "bj", "etf"] = "all"):
        return strategy.snapshot(board)

    @app.get("/api/stocks/{symbol}")
    def get_stock(symbol: str):
        stock_record(symbol)
        detail = strategy.detail(symbol)
        if capture_signals is not None:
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
        scheme = "https" if websocket.url.scheme == "wss" else "http"
        expected_origin = hosting.public_origin or f"{scheme}://{websocket.url.netloc}"
        session = websocket.cookies.get(hosting.cookie_name)
        protocols = websocket.scope.get("subprotocols", [])
        request_token = protocols[1] if len(protocols) == 2 and protocols[0] == CODESPACE_STREAM_PROTOCOL else None
        if not hosting.allows_origin(origin, expected_origin, request_token) or not hosting.authorized(session):
            await websocket.close(code=1008)
            return
        if streams is not None:
            if streams.locked():
                await websocket.close(code=1013)
                return
            await streams.acquire()
        try:
            try:
                await run_in_threadpool(stock_record, symbol)
            except (HTTPException, market.MarketError):
                await websocket.close(code=1008)
                return
            await websocket.accept(subprotocol=CODESPACE_STREAM_PROTOCOL if hosting.codespace_tunnel else None)
            while hosting.authorized(session):
                try:
                    await websocket.send_json(await run_in_threadpool(stock_quote, symbol))
                except market.MarketError as error:
                    await websocket.send_json({"error": str(error)})
                interval = 12 if market.session_state() == "open" else 45
                try:
                    message = await asyncio.wait_for(websocket.receive(), timeout=interval)
                except TimeoutError:
                    continue
                if message["type"] == "websocket.disconnect":
                    return
                await websocket.close(code=1003)
                return
            await websocket.close(code=1008)
        except (WebSocketDisconnect, OSError):
            return
        finally:
            if streams is not None:
                streams.release()
