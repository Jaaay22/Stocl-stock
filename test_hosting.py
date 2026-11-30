import unittest
from unittest.mock import patch
from urllib.parse import urlencode

import hosting


PASSWORD = "测试用访问密码 Stocl 2031"


class HostingTests(unittest.TestCase):
    def test_local_default_and_explicit_http_loopback(self):
        self.assertTrue(hosting.load_hosting({}).authorized(None))
        config = hosting.load_hosting({"STOCL_PUBLIC_ORIGIN": "http://127.0.0.1:8765/"})
        self.assertEqual(config.public_origin, "http://127.0.0.1:8765")
        self.assertEqual(set(config.allowed_hosts), {"localhost", "127.0.0.1"})
        self.assertFalse(config.cookie_secure)

    def test_render_and_public_origins_require_password_and_strict_https(self):
        for origin in ("https://stocl.onrender.com", "https://stocks.example.com/"):
            with self.subTest(origin=origin), self.assertRaisesRegex(ValueError, "STOCL_ACCESS_PASSWORD"):
                hosting.load_hosting({"RENDER_EXTERNAL_URL": origin})
        for origin in (
            "http://stocl.onrender.com", "https://stocl.onrender.com/abc",
            "https://name@stocl.onrender.com", "https://stocl.onrender.com?",
            "https://stocl.onrender.com:0", "https://stocl.onrender.com\\not-host",
            "https://stocl.onrender.com:", "https://stocl.\nonrender.com",
        ):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                hosting.load_hosting({"STOCL_PUBLIC_ORIGIN": origin, "STOCL_ACCESS_PASSWORD": PASSWORD})
        config = hosting.load_hosting({
            "STOCL_PUBLIC_ORIGIN": "https://Stocks.Example.com:443/", "RENDER_EXTERNAL_URL": "https://example.onrender.com",
            "STOCL_ACCESS_PASSWORD": PASSWORD,
        })
        self.assertEqual(config.public_origin, "https://stocks.example.com")
        self.assertIn("stocks.example.com", config.allowed_hosts)
        self.assertEqual(config.cookie_name, "__Host-stocl_session")
        self.assertTrue(config.cookie_options["secure"])
        self.assertTrue(config.cookie_options["httponly"])
        self.assertEqual(config.cookie_options["path"], "/")
        self.assertIn(config.cookie_options["samesite"], {"lax", "strict"})

    def test_codespaces_uses_only_the_derived_private_forwarded_port(self):
        env = {"CODESPACE_NAME": "friendly-forest-123", "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN": "app.github.dev"}
        config = hosting.load_hosting(env)
        self.assertEqual(config.public_origin, "https://friendly-forest-123-8765.app.github.dev")
        self.assertTrue(config.private_codespace)
        self.assertFalse(config.requires_password)
        with self.assertRaises(ValueError):
            hosting.load_hosting({**env, "PORT": "8000"})
        with self.assertRaisesRegex(ValueError, "STOCL_ACCESS_PASSWORD"):
            hosting.load_hosting({**env, "STOCL_PUBLIC_ORIGIN": config.public_origin})

    def test_signed_sessions_expire_and_are_not_shared_across_instances(self):
        env = {"RENDER_EXTERNAL_URL": "https://stocl.onrender.com", "STOCL_ACCESS_PASSWORD": PASSWORD}
        config = hosting.load_hosting(env)
        self.assertFalse(config.authorized(None))
        with patch.object(hosting, "time", return_value=1000):
            session = config.issue_session()
            self.assertTrue(config.authorized(session))
            self.assertFalse(hosting.load_hosting(env).authorized(session))
            invalid = session[:-1] + ("1" if session.endswith("0") else "0")
            self.assertFalse(config.authorized(invalid))
        with patch.object(hosting, "time", return_value=1000 + hosting.SESSION_TTL):
            self.assertFalse(config.authorized(session))
        with patch.object(hosting, "time", return_value=999):
            self.assertFalse(config.authorized(session))

    def test_codespaces_origin_rewrite_requires_browser_same_origin(self):
        config = hosting.load_hosting({
            "CODESPACE_NAME": "friendly-forest-123",
            "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN": "app.github.dev",
        })
        site = config.public_origin
        self.assertTrue(config.allows_origin(site, site))
        self.assertTrue(config.allows_origin("http://localhost:8765", site, "same-origin"))
        for origin, fetch_site in (
            ("http://localhost:8765", None),
            ("https://localhost:8765", "same-site"),
            ("http://127.0.0.1:8765", "cross-site"),
            ("https://other.app.github.dev", "same-origin"),
            ("http://localhost:8766", "same-origin"),
            (None, "same-origin"),
        ):
            with self.subTest(origin=origin, fetch_site=fetch_site):
                self.assertFalse(config.allows_origin(origin, site, fetch_site))
        hosted = hosting.load_hosting({"STOCL_PUBLIC_ORIGIN": site, "STOCL_ACCESS_PASSWORD": PASSWORD})
        self.assertFalse(hosted.allows_origin("http://localhost:8765", site, "same-origin"))

    def test_failed_attempts_are_bounded_per_client_and_globally(self):
        env = {"RENDER_EXTERNAL_URL": "https://stocl.onrender.com", "STOCL_ACCESS_PASSWORD": PASSWORD}
        with patch.object(hosting, "monotonic", return_value=1):
            config = hosting.load_hosting(env)
            for _ in range(hosting.LOGIN_CLIENT_LIMIT):
                self.assertEqual(config.attempt_login("wrong", "first"), "invalid")
            self.assertEqual(config.attempt_login(PASSWORD, "first"), "limited")
            self.assertEqual(config.attempt_login(PASSWORD, "second"), "ok")
            for index in range(hosting.LOGIN_GLOBAL_LIMIT - hosting.LOGIN_CLIENT_LIMIT):
                self.assertEqual(config.attempt_login("wrong", f"rotated-{index}"), "invalid")
            self.assertEqual(config.attempt_login(PASSWORD, "second"), "limited")
        with patch.object(hosting, "monotonic", return_value=1 + hosting.LOGIN_WINDOW):
            self.assertEqual(config.attempt_login(PASSWORD, "first"), "ok")


class LoginRequest:
    def __init__(self, chunks, content_type="application/x-www-form-urlencoded; charset=utf-8"):
        self.headers = {"content-type": content_type}
        self.chunks = chunks

    async def stream(self):
        for chunk in self.chunks:
            yield chunk


class LoginFormTests(unittest.IsolatedAsyncioTestCase):
    async def test_form_uses_exact_password_and_caps_the_input(self):
        payload = urlencode({"password": PASSWORD + " ?%+"}).encode()
        self.assertEqual(await hosting.read_login_password(LoginRequest([payload[:7], payload[7:]])), PASSWORD + " ?%+")
        for bad in (
            LoginRequest([b"password=" + b"x" * hosting.LOGIN_BODY_LIMIT]),
            LoginRequest([b"password=test&password=other"]), LoginRequest([b"password=%ff"]),
            LoginRequest([b"password=%zz"]), LoginRequest([payload], "multipart/form-data"),
        ):
            with self.assertRaises(ValueError):
                await hosting.read_login_password(bad)


if __name__ == "__main__":
    unittest.main()
