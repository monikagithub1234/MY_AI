"""Automated unit and API integration tests for MY AI (run with: python -m unittest discover tests)."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Isolate test DB and uploads before importing app
_TMP = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = str(Path(_TMP.name) / "test_my_ai.db")
os.environ["UPLOAD_FOLDER"] = str(Path(_TMP.name) / "uploads")
os.environ["GEMINI_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""
os.environ["OPENROUTER_API_KEY"] = ""
os.environ["ENABLE_WEB_SEARCH"] = "false"

import app as my_ai_app  # noqa: E402
from backend import ai_service, voice_service  # noqa: E402
from database import db  # noqa: E402


# Minimal valid 1x1 PNG image bytes
_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


class MyAITestCase(unittest.TestCase):
    def setUp(self):
        db.init_db(force=True)
        db.clear_all_conversations()
        self.client = my_ai_app.app.test_client()

    def test_index_loads(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"MY AI", res.data)
        self.assertIn(b"Your AI. Your Voice. Your World.", res.data)

    def test_health_and_bootstrap_hide_secrets(self):
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        data = health.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("providers_configured", data)

        boot = self.client.get("/api/bootstrap")
        self.assertEqual(boot.status_code, 200)
        boot_json = boot.get_json()
        self.assertGreaterEqual(len(boot_json["voices"]), 10)
        for p in boot_json["providers"]:
            self.assertNotIn("api_key", p)

    def test_preferences_persistence(self):
        res = self.client.patch(
            "/api/preferences",
            json={
                "theme": "light",
                "voice_id": "en-IN-NeerjaNeural",
                "voice_speed": 1.25,
                "voice_pitch": 5,
                "assistant_name": "NOVA",
            },
        )
        self.assertEqual(res.status_code, 200)
        prefs = res.get_json()["preferences"]
        self.assertEqual(prefs["theme"], "light")
        self.assertEqual(prefs["voice_id"], "en-IN-NeerjaNeural")
        self.assertEqual(prefs["voice_speed"], 1.25)
        self.assertEqual(prefs["assistant_name"], "NOVA")

    def test_chat_validation_and_unconfigured_error(self):
        empty = self.client.post("/api/chat", json={"message": "   "})
        self.assertEqual(empty.status_code, 400)

        res = self.client.post("/api/chat", json={"message": "Hello"})
        self.assertEqual(res.status_code, 503)
        self.assertIn("No free AI provider API key", res.get_json()["error"])

    @patch.object(ai_service, "generate_reply")
    def test_chat_conversation_lifecycle_and_regenerate(self, mock_gen):
        mock_gen.return_value = {
            "text": "Here is Python:\n```python\nprint('hi')\n```",
            "provider": "gemini",
            "model": "gemini-2.5-flash",
            "failover_note": "",
        }
        res = self.client.post("/api/chat", json={"message": "Show a Python hello world"})
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        cid = payload["conversation"]["id"]
        self.assertEqual(payload["assistant_message"]["provider"], "gemini")

        # Follow-up preserves context
        mock_gen.return_value["text"] = "It prints hi to stdout."
        res2 = self.client.post("/api/chat", json={"conversation_id": cid, "message": "Explain that"})
        self.assertEqual(res2.status_code, 200)

        # Regenerate replaces last assistant reply
        mock_gen.return_value["text"] = "The print() function outputs text."
        regen = self.client.post("/api/chat/regenerate", json={"conversation_id": cid})
        self.assertEqual(regen.status_code, 200)
        self.assertIn("print()", regen.get_json()["assistant_message"]["content"])

        # Export & Delete
        exp = self.client.get("/api/export")
        self.assertEqual(exp.status_code, 200)
        self.assertEqual(len(exp.get_json()["conversations"]), 1)

        dele = self.client.delete(f"/api/conversations/{cid}")
        self.assertEqual(dele.status_code, 200)
        missing = self.client.get(f"/api/conversations/{cid}")
        self.assertEqual(missing.status_code, 404)

    def test_avatar_upload_validation_and_reset(self):
        # Reject non-image spoofed file
        bad = self.client.post(
            "/api/avatar",
            data={"avatar": (io.BytesIO(b"not-an-image"), "hack.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad.status_code, 400)

        # Reject invalid extension
        bad_ext = self.client.post(
            "/api/avatar",
            data={"avatar": (io.BytesIO(_TINY_PNG), "script.exe")},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_ext.status_code, 400)

        # Accept valid PNG and reset
        good = self.client.post(
            "/api/avatar",
            data={"avatar": (io.BytesIO(_TINY_PNG), "face.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(good.status_code, 200)
        self.assertTrue(good.get_json()["avatar_url"].startswith("/static/uploads/avatar_"))

        rm = self.client.delete("/api/avatar")
        self.assertEqual(rm.status_code, 200)
        self.assertEqual(rm.get_json()["avatar_url"], "")

    def test_voice_text_cleaning(self):
        cleaned = voice_service.clean_text_for_speech(
            "## Title\nCheck [docs](https://example.com) and ```python\nx=1\n``` [1]"
        )
        self.assertNotIn("```", cleaned)
        self.assertNotIn("https://", cleaned)
        self.assertIn("docs", cleaned)

    def test_voice_reference_upload_requires_consent_and_validates_audio(self):
        fake_mp3 = b"ID3\x03\x00\x00\x00\x00\x00\x10" + b"\x00" * 64
        # Reject missing consent
        no_consent = self.client.post(
            "/api/voice-reference",
            data={"audio": (io.BytesIO(fake_mp3), "sample.mp3"), "consent_confirmed": "false"},
            content_type="multipart/form-data",
        )
        self.assertEqual(no_consent.status_code, 400)

        # Reject invalid extension
        bad_ext = self.client.post(
            "/api/voice-reference",
            data={"audio": (io.BytesIO(fake_mp3), "sample.exe"), "consent_confirmed": "true"},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_ext.status_code, 400)

        # Reject non-audio payload
        bad_content = self.client.post(
            "/api/voice-reference",
            data={"audio": (io.BytesIO(b"plain text file!!"), "sample.wav"), "consent_confirmed": "true"},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_content.status_code, 400)

        # Accept valid MP3 header with consent & clean up
        ok = self.client.post(
            "/api/voice-reference",
            data={
                "audio": (io.BytesIO(fake_mp3), "v_sample.mp3"),
                "consent_confirmed": "true",
                "ref_text": "Hello world",
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(ok.status_code, 200)
        body = ok.get_json()
        self.assertTrue(body["voice_ref_url"].startswith("/static/uploads/voices/voice_ref_"))
        self.assertEqual(body["preferences"]["voice_ref_text"], "Hello world")

        rm = self.client.delete("/api/voice-reference")
        self.assertEqual(rm.status_code, 200)
        self.assertEqual(rm.get_json()["preferences"]["voice_ref_url"], "")


if __name__ == "__main__":
    unittest.main()
