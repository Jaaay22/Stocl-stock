import asyncio
import json
import re
import unittest
from unittest.mock import patch

import public_server


CODESPACE_ENV = {
    "CODESPACE_NAME": "stocl-test",
    "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN": "app.github.dev",
    "PORT": "8766",
}
HOST = "stocl-test-8766.app.github.dev"


async def exchange(app, path, *, method="GET", host=HOST, query=b"", protocols=None):
    websocket = protocols is not None
    scope = {
        "type": "websocket" if websocket else "http",
        "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1",
        "scheme": "wss" if websocket else "https",
        "path": path,
        "root_path": "",
        "query_string": query,
        "headers": [(b"host", host.encode())],
    }
    inbox = asyncio.Queue()
    if websocket:
        scope["subprotocols"] = protocols
        inbox.put_nowait({"type": "websocket.connect"})
        inbox.put_nowait({"type": "websocket.disconnect", "code": 1000})
    else:
        scope["method"] = method
        inbox.put_nowait({"type": "http.request", "body": b"", "more_body": False})
    messages = []

    async def send(message):
        messages.append(message)

    await asyncio.wait_for(app(scope, inbox.get, send), timeout=3)
    return messages


def http_body(messages):
    return b"".join(message.get("body", b"") for message in messages)


class PublicServerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        with patch.dict("os.environ", CODESPACE_ENV, clear=True):
            self.app = public_server.create_app()

    async def test_only_public_market_and_static_routes_are_mounted(self):
        homepage = await exchange(self.app, "/")
        self.assertEqual(homepage[0]["status"], 200)
        self.assertIn(b'name="stocl-public" content="true"', http_body(homepage))
        headers = dict(homepage[0]["headers"])
        self.assertIn(f'wss://{HOST}'.encode(), headers[b"content-security-policy"])
        self.assertEqual(headers[b"cache-control"], b"no-store")
        self.assertEqual((await exchange(self.app, "/healthz", host="127.0.0.1"))[0]["status"], 200)
        self.assertEqual((await exchange(self.app, "/", host="stocl-test-8765.app.github.dev"))[0]["status"], 400)
        with patch("strategy.snapshot", return_value={"rows": [{"symbol": "510300"}]}) as snapshot:
            quotes = await exchange(self.app, "/api/screener", query=b"board=etf")
            self.assertEqual(quotes[0]["status"], 200)
            snapshot.assert_called_once_with("etf")
        for method, path in (
            ("GET", "/api/settings"), ("PUT", "/api/settings"), ("GET", "/api/watchlist"),
            ("POST", "/api/watchlist"), ("GET", "/api/review"), ("POST", "/api/alerts"),
            ("POST", "/api/ai/test"), ("POST", "/api/ai/analyze"), ("GET", "/.stocl/credentials.key"),
        ):
            with self.subTest(method=method, path=path):
                self.assertEqual((await exchange(self.app, path, method=method))[0]["status"], 404)

    async def test_public_websocket_requires_its_page_token(self):
        home = http_body(await exchange(self.app, "/"))
        token = re.search(rb'name="stocl-request-token" content="([^"]+)"', home).group(1).decode()
        path = "/api/stocks/510300/stream"
        quote = {"symbol": "510300", "price": 4.2}
        with patch("market.stock", return_value=quote) as lookup, patch("market.quotes", return_value={"510300": quote}):
            denied = await exchange(self.app, path, protocols=["stocl-v1", "invalid"])
            self.assertEqual(denied[0]["type"], "websocket.close")
            self.assertEqual(denied[0]["code"], 1008)
            lookup.assert_not_called()
            accepted = await exchange(self.app, path, protocols=["stocl-v1", token])
        self.assertEqual(accepted[0]["subprotocol"], "stocl-v1")
        self.assertEqual(json.loads(accepted[1]["text"]), quote)
