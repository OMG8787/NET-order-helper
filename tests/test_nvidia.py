"""NVIDIA（build.nvidia.com）：用假的 openai 用戶端檢查送出的請求格式與回應處理，不連網、不花費。"""
import json
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import ai, defaults  # noqa: E402


class FakeOpenAI:
    calls = []
    reply = '```json\n{"improve":["ok"],"notice":[]}\n```'
    reject_nvext = False

    def __init__(self, api_key, base_url=None, timeout=None):
        FakeOpenAI.base_url = base_url
        raw = types.SimpleNamespace(create=self._create_raw)  # 照真的 SDK：with_raw_response.create → 有 headers 與 parse()
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._create, with_raw_response=raw))

    def _create(self, **kw):
        FakeOpenAI.calls.append(kw)
        if FakeOpenAI.reject_nvext and "extra_body" in kw:
            raise FakeBadRequest("Unsupported parameter: nvext")
        msg = types.SimpleNamespace(content=FakeOpenAI.reply)
        usage = types.SimpleNamespace(prompt_tokens=1200, completion_tokens=300, total_tokens=1500)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)], usage=usage)

    def _create_raw(self, **kw):
        resp = self._create(**kw)
        return types.SimpleNamespace(headers={"x-ratelimit-remaining-requests": "39", "x-ratelimit-limit-requests": "40"},
                                     parse=lambda: resp)


class FakeBadRequest(Exception):
    pass


class TestNvidia(unittest.TestCase):
    def setUp(self):
        import openai
        self.orig = (openai.OpenAI, openai.BadRequestError)
        openai.OpenAI, openai.BadRequestError = FakeOpenAI, FakeBadRequest
        FakeOpenAI.calls, FakeOpenAI.reject_nvext = [], False
        self.s = {"provider": "nvidia", "api_keys": {"nvidia": "nvapi-x"}, "models": {"nvidia": "vendor/some-vlm"},
                  "backup_models": {"nvidia": ""}}

    def tearDown(self):
        import openai
        openai.OpenAI, openai.BadRequestError = self.orig

    def test_registered(self):
        self.assertIn("nvidia", defaults.default_settings()["api_keys"])

    def test_request_shape_and_fenced_json(self):
        out = ai._call(self.s, "系統", "文字", [], ai.COMMENT_SCHEMA, "x", retry_delays=(0,))
        self.assertEqual(out, {"improve": ["ok"], "notice": []})  # ```json 包起來也能解析
        kw = FakeOpenAI.calls[0]
        self.assertEqual(FakeOpenAI.base_url, "https://integrate.api.nvidia.com/v1")
        self.assertEqual(kw["model"], "vendor/some-vlm")
        self.assertEqual(kw["extra_body"], {"nvext": {"guided_json": ai.COMMENT_SCHEMA}})
        self.assertIn("JSON Schema", kw["messages"][0]["content"])

    def test_images_sent_as_data_url(self):
        import tempfile
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.png"
            Image.new("RGB", (20, 20), "white").save(p)
            ai._call(self.s, "", "t", [p], ai.COMMENT_SCHEMA, "x", retry_delays=(0,))
        parts = FakeOpenAI.calls[0]["messages"][1]["content"]
        self.assertTrue(parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))

    def test_fallback_when_guided_json_unsupported(self):
        FakeOpenAI.reject_nvext = True
        out = ai._call(self.s, "", "t", [], ai.COMMENT_SCHEMA, "x", retry_delays=(0,))
        self.assertEqual(out["improve"], ["ok"])
        self.assertNotIn("extra_body", FakeOpenAI.calls[-1])

    def test_usage_and_rate_recorded(self):
        info = {}
        ai._call(self.s, "", "t", [], ai.COMMENT_SCHEMA, "x", info, retry_delays=(0,))
        self.assertEqual(info["usage"], {"input": 1200, "output": 300, "total": 1500})
        self.assertEqual((info["rate"]["requests_remaining"], info["rate"]["requests_limit"]), (39, 40))

    def test_strip_json(self):
        self.assertEqual(json.loads(ai._strip_json('說明文字 {"a": 1} 結尾')), {"a": 1})


if __name__ == "__main__":
    unittest.main()
