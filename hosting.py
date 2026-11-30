"""Origin configuration and single-user access for hosted Stocl instances."""

import hashlib
import hmac
import os
import re
import secrets
from threading import Lock
from time import monotonic, time
from urllib.parse import parse_qs, urlsplit


LOCAL_HOSTS = ("localhost", "127.0.0.1")
CODESPACE_PORT = "8765"
PUBLIC_CODESPACE_PORT = "8766"
CODESPACE_STREAM_PROTOCOL = "stocl-v1"
SESSION_TTL = 12 * 60 * 60
LOGIN_BODY_LIMIT = 4096
PASSWORD_BYTE_LIMIT = 1024
LOGIN_WINDOW = 15 * 60
LOGIN_CLIENT_LIMIT = 6
LOGIN_GLOBAL_LIMIT = 48

_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_SESSION = re.compile(r"([0-9]{1,12})\.([A-Za-z0-9_-]{24})\.([0-9a-f]{64})")
_MALFORMED_PERCENT = re.compile(r"%(?![0-9a-fA-F]{2})")

LOGIN_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>登录 Stocl</title>
<style>
  :root{font:16px system-ui,sans-serif;color:#202743;background:#f2f4fa}
  body{margin:0;min-height:100vh;display:grid;place-items:center}
  main{box-sizing:border-box;width:min(27rem,calc(100% - 2rem));padding:2rem;
       background:white;border:1px solid #dbe1f0;border-radius:14px}
  h1{margin:0 0 1.5rem;font-size:1.4rem}
  label,input,button{display:block;box-sizing:border-box;width:100%;font:inherit}
  input,button{margin:.45rem 0 1rem;padding:.65rem;border:1px solid #8a95af;border-radius:6px}
  button{margin-bottom:0;background:#403baf;color:white;cursor:pointer}
</style>
</head>
<body><main><h1>登录 Stocl</h1>
<form action="/login" method="post">
<label for="password">访问密码</label>
<input id="password" name="password" type="password" autocomplete="current-password" required>
<button type="submit">登录</button>
</form></main></body>
</html>"""


def _valid_domain(host):
    labels = host.split(".")
    return (len(host) <= 253 and len(labels) > 1 and not labels[-1].isdigit()
            and all(_DNS_LABEL.fullmatch(label) for label in labels))


def _parse_origin(value):
    # urlsplit strips some whitespace, so reject control characters before parsing.
    if not value or any(ord(char) <= 32 or ord(char) >= 127 or char in "?#\\" for char in value):
        raise ValueError("STOCL_PUBLIC_ORIGIN 必须是有效的 HTTPS 站点地址。")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or ""
        port = parsed.port
    except ValueError:
        raise ValueError("STOCL_PUBLIC_ORIGIN 必须是有效的 HTTPS 站点地址。") from None
    authority = host if port is None else f"{host}:{port}"
    if (parsed.netloc.lower() != authority or parsed.path not in ("", "/") or port == 0
            or (host not in LOCAL_HOSTS and not _valid_domain(host))):
        raise ValueError("STOCL_PUBLIC_ORIGIN 只能包含站点协议、域名和可选端口。")
    if parsed.scheme != "https" and not (parsed.scheme == "http" and host in LOCAL_HOSTS):
        raise ValueError("线上 Stocl 地址必须使用 HTTPS。")
    default_port = 443 if parsed.scheme == "https" else 80
    return f"{parsed.scheme}://{host if port == default_port else authority}", host


class Hosting:
    def __init__(self, public_origin, public_host, password, *, codespace_tunnel=False):
        self.public_origin = public_origin
        self.codespace_tunnel = codespace_tunnel
        self.allowed_hosts = tuple(dict.fromkeys((*LOCAL_HOSTS, public_host))) if public_host else LOCAL_HOSTS
        self.requires_password = bool(password)
        self.codespace_request_token = secrets.token_urlsafe(32) if codespace_tunnel else None
        self.cookie_secure = bool(public_origin and public_origin.startswith("https://"))
        self.cookie_name = "__Host-stocl_session" if self.cookie_secure else "stocl_session"
        self._password_digest = hashlib.sha256(password.encode()).digest() if password else None
        self._session_secret = secrets.token_bytes(32) if password else None
        self._login_lock = Lock()
        self._failure_window = monotonic()
        self._failures = {}
        self._total_failures = 0

    @property
    def cookie_options(self):
        return {
            "max_age": SESSION_TTL, "path": "/", "secure": self.cookie_secure,
            "httponly": True, "samesite": "lax",
        }

    def allows_origin(self, origin, site_origin, request_token=None):
        # The Codespaces tunnel can rewrite Origin. Require proof that the client
        # could read our HTML through the browser's same-origin policy.
        if self.codespace_tunnel:
            return bool(request_token and request_token.isascii()
                        and hmac.compare_digest(self.codespace_request_token, request_token))
        return origin == site_origin or (not self.public_origin and not origin)

    def attempt_login(self, password, client_id=""):
        """Check the access password without retaining it or exposing it in errors."""
        if self._password_digest is None:
            return "invalid"
        with self._login_lock:
            now = monotonic()
            if now - self._failure_window >= LOGIN_WINDOW:
                self._failure_window = now
                self._failures.clear()
                self._total_failures = 0
            failed = self._failures.get(client_id, 0)
            if failed >= LOGIN_CLIENT_LIMIT or self._total_failures >= LOGIN_GLOBAL_LIMIT:
                return "limited"
            supplied = hashlib.sha256(password.encode()).digest()
            if hmac.compare_digest(self._password_digest, supplied):
                self._failures.pop(client_id, None)
                return "ok"
            self._failures[client_id] = failed + 1
            self._total_failures += 1
            return "invalid"

    def _signature(self, payload):
        return hmac.new(self._session_secret, payload.encode("ascii"), hashlib.sha256).hexdigest()

    def issue_session(self):
        if not self.requires_password:
            raise RuntimeError("当前部署未启用密码访问。")
        payload = f"{int(time())}.{secrets.token_urlsafe(18)}"
        return f"{payload}.{self._signature(payload)}"

    def authorized(self, cookie):
        """Apply the same signed session check to HTTP and WebSocket requests."""
        if not self.requires_password:
            return True
        match = _SESSION.fullmatch(cookie) if isinstance(cookie, str) else None
        if match is None:
            return False
        issued, nonce, signature = match.groups()
        if not 0 <= int(time()) - int(issued) < SESSION_TTL:
            return False
        return hmac.compare_digest(signature, self._signature(f"{issued}.{nonce}"))


def _codespace_origin(env, port):
    name = env.get("CODESPACE_NAME", "")
    domain = env.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "")
    if not (name or domain):
        return None
    if not _DNS_LABEL.fullmatch(name) or not _valid_domain(domain) or len(name) + len(port) + 1 > 63:
        raise ValueError("Codespaces 转发域名或实例名称无效。")
    if env.get("PORT", port) != port:
        raise ValueError(f"请使用 Codespaces 的 {port} 转发端口。")
    return f"https://{name}-{port}.{domain}"


def load_public_hosting(env=None):
    """Configure the separate read-only server without loading admin credentials."""
    env = os.environ if env is None else env
    configured_origin = _codespace_origin(env, PUBLIC_CODESPACE_PORT)
    origin, host = _parse_origin(configured_origin) if configured_origin else (None, None)
    return Hosting(origin, host, "", codespace_tunnel=bool(configured_origin))


def load_hosting(env=None):
    """Build effective hosting settings and fail closed for passwordless public hosts."""
    env = os.environ if env is None else env
    configured_origin = env.get("STOCL_PUBLIC_ORIGIN") or env.get("RENDER_EXTERNAL_URL")
    codespace_origin = None if configured_origin else _codespace_origin(env, CODESPACE_PORT)
    origin_url = configured_origin or codespace_origin
    origin, host = _parse_origin(origin_url) if origin_url else (None, None)
    password = "" if codespace_origin else env.get("STOCL_ACCESS_PASSWORD", "")
    needs_password = host is not None and host not in LOCAL_HOSTS and not codespace_origin
    if needs_password or password:
        if (len(password) < 16 or not password.strip() or len(password.encode()) > PASSWORD_BYTE_LIMIT
                or any(char in password for char in "\r\n\0")):
            raise ValueError("请将 STOCL_ACCESS_PASSWORD 设为至少 16 个字符的访问密码。")
    return Hosting(origin, host, password, codespace_tunnel=bool(codespace_origin))


def browser_security_headers(site_origin):
    site = urlsplit(site_origin)
    stream_scheme = "wss" if site.scheme == "https" else "ws"
    return {
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY",
        "Content-Security-Policy": (
            f"default-src 'self'; connect-src 'self' {stream_scheme}://{site.netloc}; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'self'; "
            "img-src 'self' data:; style-src 'self' 'unsafe-inline'"
        ),
    }


async def read_login_password(request):
    """Parse the small URL-encoded login form without a multipart dependency."""
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if content_type != "application/x-www-form-urlencoded":
        raise ValueError("请从 Stocl 登录页面提交访问密码。")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > LOGIN_BODY_LIMIT:
            raise ValueError("登录请求过大。")
        body.extend(chunk)
    try:
        encoded = body.decode("ascii")
        if _MALFORMED_PERCENT.search(encoded):
            raise ValueError
        fields = parse_qs(encoded, keep_blank_values=True, strict_parsing=True, max_num_fields=1, errors="strict")
        return fields["password"][0]
    except (ValueError, KeyError):
        raise ValueError("登录请求格式无效。") from None
