import io
import json
import unittest
from email.message import Message
from urllib.error import HTTPError, URLError
from urllib.request import HTTPSHandler, ProxyHandler, build_opener
from urllib.response import addinfourl
from unittest.mock import patch

import ai_providers


FAKE_KEY = "mock-key-for-tests"
SNAPSHOT = {"symbol": "600000", "score": 61, "signal": "观察"}
EXPLANATION = "该规则信号处于观察区间。"


class ProviderTests(unittest.TestCase):
    def test_request_and_response_for_each_provider(self):
        openai_response = {
            "status": "completed",
            "output": [
                {"type": "reasoning", "summary": []},
                {"type": "message", "content": [{"type": "output_text", "text": EXPLANATION}]},
            ],
        }
        gemini_response = {
            "candidates": [{"finishReason": "STOP", "content": {"parts": [
                {"text": "100", "thought": True}, {"text": EXPLANATION},
            ]}}],
        }
        chat_response = {
            "choices": [{"finish_reason": "stop", "message": {"content": EXPLANATION}}],
        }
        cases = [
            ("openai", "", "https://api.openai.com/v1/responses", openai_response),
            ("gemini", "", "https://generativelanguage.googleapis.com/v1beta/models/"
                           "gemini-3.5-flash-lite:generateContent", gemini_response),
            ("deepseek", "", "https://api.deepseek.com/chat/completions", chat_response),
            ("qwen", "cn", "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
             chat_response),
            ("qwen", "intl", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
             chat_response),
        ]
        for provider, region, url, response in cases:
            with self.subTest(provider=provider, region=region):
                config = ai_providers.validate(provider, "", FAKE_KEY, region)
                encoded = json.dumps(response).encode()
                with patch.object(ai_providers._opener, "open", return_value=io.BytesIO(encoded)) as send:
                    self.assertEqual(ai_providers.ask(config, SNAPSHOT), EXPLANATION)
                request = send.call_args.args[0]
                payload = json.loads(request.data)
                self.assertEqual(request.full_url, url)
                self.assertEqual(request.get_method(), "POST")
                self.assertNotIn(FAKE_KEY, request.data.decode())
                self.assertGreater(send.call_args.kwargs["timeout"], 0)
                if provider == "gemini":
                    self.assertEqual(request.get_header("X-goog-api-key"), FAKE_KEY)
                    self.assertIsNone(request.get_header("Authorization"))
                    self.assertEqual(json.loads(payload["contents"][0]["parts"][0]["text"]), SNAPSHOT)
                    self.assertEqual(payload["generationConfig"]["thinkingConfig"]["thinkingLevel"], "MINIMAL")
                    continue
                self.assertEqual(request.get_header("Authorization"), f"Bearer {FAKE_KEY}")
                self.assertEqual(payload["model"], ai_providers.CATALOG[provider]["defaultModel"])
                if provider == "openai":
                    self.assertIs(payload["store"], False)
                    self.assertEqual(json.loads(payload["input"]), SNAPSHOT)
                    continue
                self.assertEqual(json.loads(payload["messages"][1]["content"]), SNAPSHOT)
                if provider == "deepseek":
                    self.assertEqual(payload["thinking"], {"type": "disabled"})
                else:
                    self.assertIs(payload["enable_thinking"], False)

    def test_connection_check_does_not_send_or_expose_stock_data(self):
        config = ai_providers.validate("deepseek", "", FAKE_KEY)
        body = {"choices": [{"message": {"content": FAKE_KEY}}]}
        with patch.object(ai_providers._opener, "open", return_value=io.BytesIO(json.dumps(body).encode())) as send:
            self.assertEqual(ai_providers.ask(config, SNAPSHOT, mode="test"), "连接成功")
        request = send.call_args.args[0]
        self.assertNotIn(SNAPSHOT["symbol"], request.data.decode())
        self.assertLess(json.loads(request.data)["max_tokens"], 200)

    def test_provider_errors_redact_vendor_payloads_and_timeout(self):
        config = ai_providers.validate("qwen", "", FAKE_KEY)
        bad_key = HTTPError(ai_providers.QWEN_URLS["cn"], 401, FAKE_KEY, {}, io.BytesIO(FAKE_KEY.encode()))
        cases = [(bad_key, 401), (URLError(TimeoutError(FAKE_KEY)), 504)]
        for upstream, status in cases:
            with self.subTest(status=status):
                with patch.object(ai_providers._opener, "open", side_effect=upstream):
                    with self.assertRaises(ai_providers.ProviderError) as caught:
                        ai_providers.ask(config, SNAPSHOT)
                self.assertEqual(caught.exception.status, status)
                self.assertNotIn(FAKE_KEY, str(caught.exception))
                self.assertTrue(caught.exception.__suppress_context__)

    def test_validate_rejects_invalid_key_model_and_region(self):
        with self.assertRaises(ai_providers.ProviderError):
            ai_providers.validate("openai", "", "key\r\nOther: injected")
        with self.assertRaises(ai_providers.ProviderError):
            ai_providers.validate("gemini", "test?custom=1", FAKE_KEY)
        with self.assertRaises(ai_providers.ProviderError):
            ai_providers.validate("qwen", "", FAKE_KEY, "https://example.invalid")

    def test_reject_unverified_numbers_and_truncated_analysis(self):
        config = ai_providers.validate("deepseek", "", FAKE_KEY)
        for content, reason in [("目标价三百元", "stop"), ("预计上涨42%", "stop"), (EXPLANATION, "length")]:
            with self.subTest(content=content, reason=reason):
                body = {"choices": [{"finish_reason": reason, "message": {"content": content}}]}
                with patch.object(ai_providers._opener, "open", return_value=io.BytesIO(json.dumps(body).encode())):
                    with self.assertRaises(ai_providers.ProviderError):
                        ai_providers.ask(config, SNAPSHOT)

    def test_redirect_never_follows_the_destination(self):
        opened = []

        class RedirectSource(HTTPSHandler):
            def https_open(self, request):
                opened.append(request.full_url)
                headers = Message()
                headers["Location"] = "https://other.example.invalid/collect"
                response = addinfourl(io.BytesIO(), headers, request.full_url, 302)
                response.msg = "Found"
                return response

        opener = build_opener(ProxyHandler({}), RedirectSource(), ai_providers.NoRedirect())
        config = ai_providers.validate("openai", "", FAKE_KEY)
        with patch.object(ai_providers, "_opener", opener):
            with self.assertRaisesRegex(ai_providers.ProviderError, "重定向"):
                ai_providers.ask(config, SNAPSHOT)
        self.assertEqual(opened, ["https://api.openai.com/v1/responses"])


if __name__ == "__main__":
    unittest.main()
