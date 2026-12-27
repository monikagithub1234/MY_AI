"""MY AI - Personal AI Assistant (Flask Production Application)."""

from __future__ import annotations

import logging
import re
from typing import Any

from flask import Flask, Response, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from backend import ai_service, avatar_service, chat_service, voice_clone_service, voice_service
from config.settings import BASE_DIR, settings
from database import db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("my_ai")

_ID_RE = re.compile(r"^[a-f0-9]{16,64}$")


def _valid_id(raw: str) -> bool:
    return bool(_ID_RE.match(raw or ""))


def create_app() -> Flask:
    settings.ensure_directories()
    db.init_db()

    application = Flask(
        __name__,
        template_folder=str(BASE_DIR / "frontend" / "templates"),
        static_folder=str(BASE_DIR / "frontend" / "static"),
        static_url_path="/static",
    )
    application.config["SECRET_KEY"] = settings.SECRET_KEY
    application.config["MAX_CONTENT_LENGTH"] = settings.MAX_CONTENT_LENGTH

    @application.after_request
    def _security_headers(resp: Response) -> Response:
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return resp

    @application.errorhandler(RequestEntityTooLarge)
    def _handle_large_file(_err: Exception):
        limit = max(settings.MAX_UPLOAD_MB, settings.MAX_AUDIO_MB)
        return jsonify({"error": f"Upload exceeds maximum allowed size ({limit} MB)."}), 413

    @application.errorhandler(404)
    def _handle_404(_err: Exception):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Endpoint not found."}), 404
        return render_template("index.html", app_name=settings.APP_NAME, tagline=settings.APP_TAGLINE), 404

    @application.errorhandler(500)
    def _handle_500(err: Exception):
        logger.exception("Unhandled server error: %s", err)
        if request.path.startswith("/api/"):
            return jsonify({"error": "An internal server error occurred."}), 500
        return jsonify({"error": "Internal server error."}), 500

    # ------------------------------------------------------------------
    # Frontend Entry
    # ------------------------------------------------------------------
    @application.route("/")
    def index():
        return render_template(
            "index.html",
            app_name=settings.APP_NAME,
            tagline=settings.APP_TAGLINE,
            app_version=settings.APP_VERSION,
        )

    # ------------------------------------------------------------------
    # Health & System Status (No secrets ever exposed!)
    # ------------------------------------------------------------------
    @application.route("/api/health", methods=["GET"])
    def health():
        configured = ai_service.get_configured_providers()
        return jsonify(
            {
                "status": "ok",
                "app": settings.APP_NAME,
                "version": settings.APP_VERSION,
                "providers_configured": len(configured),
                "configured_provider_ids": configured,
                "web_search_enabled": settings.ENABLE_WEB_SEARCH,
                "edge_tts_enabled": settings.ENABLE_EDGE_TTS,
                "voice_clone_enabled": settings.ENABLE_VOICE_CLONE,
            }
        )

    @application.route("/api/bootstrap", methods=["GET"])
    def bootstrap():
        return jsonify(
            {
                "app": settings.APP_NAME,
                "tagline": settings.APP_TAGLINE,
                "version": settings.APP_VERSION,
                "preferences": db.get_preferences(),
                "providers": settings.provider_status(),
                "configured_count": len(ai_service.get_configured_providers()),
                "voices": voice_service.list_voices(),
                "conversations": db.list_conversations(),
                "capabilities": {
                    "web_search_enabled": settings.ENABLE_WEB_SEARCH,
                    "edge_tts_enabled": settings.ENABLE_EDGE_TTS,
                    "voice_clone_enabled": settings.ENABLE_VOICE_CLONE,
                    "voice_clone_space": settings.VOICE_CLONE_SPACE,
                    "max_upload_mb": settings.MAX_UPLOAD_MB,
                    "max_audio_mb": settings.MAX_AUDIO_MB,
                    "max_message_chars": settings.MAX_MESSAGE_CHARS,
                },
            }
        )

    # ------------------------------------------------------------------
    # Preferences & Export
    # ------------------------------------------------------------------
    @application.route("/api/preferences", methods=["GET"])
    def get_preferences():
        return jsonify({"preferences": db.get_preferences()})

    @application.route("/api/preferences", methods=["POST", "PATCH", "PUT"])
    def update_preferences():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON body."}), 400

        cleaned: dict[str, Any] = {}
        if "assistant_name" in payload:
            name = str(payload["assistant_name"]).strip()[:32]
            cleaned["assistant_name"] = name or settings.APP_NAME
        if "theme" in payload and payload["theme"] in ("dark", "light"):
            cleaned["theme"] = payload["theme"]
        if "ai_provider" in payload and payload["ai_provider"] in ("auto", "gemini", "groq", "openrouter"):
            cleaned["ai_provider"] = payload["ai_provider"]
        if "response_style" in payload and payload["response_style"] in ("concise", "balanced", "detailed"):
            cleaned["response_style"] = payload["response_style"]
        if "web_search_mode" in payload and payload["web_search_mode"] in ("auto", "always", "off"):
            cleaned["web_search_mode"] = payload["web_search_mode"]
        if "voice_engine" in payload and payload["voice_engine"] in ("edge", "browser", "clone"):
            cleaned["voice_engine"] = payload["voice_engine"]
        if "voice_id" in payload and payload["voice_id"] in voice_service.ALLOWED_VOICE_IDS:
            cleaned["voice_id"] = payload["voice_id"]
        if "browser_voice_name" in payload:
            cleaned["browser_voice_name"] = str(payload["browser_voice_name"])[:160]
        if "voice_ref_text" in payload:
            cleaned["voice_ref_text"] = str(payload["voice_ref_text"]).strip()[:600]
        if "voice_speed" in payload:
            try:
                cleaned["voice_speed"] = max(0.6, min(1.6, round(float(payload["voice_speed"]), 2)))
            except (TypeError, ValueError):
                pass
        if "voice_pitch" in payload:
            try:
                cleaned["voice_pitch"] = max(-20, min(20, int(round(float(payload["voice_pitch"])))))
            except (TypeError, ValueError):
                pass
        for bool_key in ("auto_speak", "muted", "show_captions", "reduced_motion"):
            if bool_key in payload:
                cleaned[bool_key] = bool(payload[bool_key])
        if "avatar_style" in payload and payload["avatar_style"] in ("frame", "orb", "portrait"):
            cleaned["avatar_style"] = payload["avatar_style"]
        if "avatar_fit_y" in payload:
            try:
                cleaned["avatar_fit_y"] = max(0, min(100, int(payload["avatar_fit_y"])))
            except (TypeError, ValueError):
                pass
        if "ui_mode" in payload and payload["ui_mode"] in ("split", "call"):
            cleaned["ui_mode"] = payload["ui_mode"]

        saved = db.save_preferences(cleaned)
        return jsonify({"preferences": saved})

    @application.route("/api/export", methods=["GET"])
    def export_data():
        return jsonify(db.export_all_data())

    # ------------------------------------------------------------------
    # Conversations & Messages
    # ------------------------------------------------------------------
    @application.route("/api/conversations", methods=["GET"])
    def list_conversations():
        q = request.args.get("q", "")
        return jsonify({"conversations": db.list_conversations(query=q)})

    @application.route("/api/conversations", methods=["POST"])
    def create_conversation():
        payload = request.get_json(silent=True) or {}
        title = str(payload.get("title") or "New Conversation")[:90]
        conv = db.create_conversation(title=title)
        return jsonify({"conversation": conv}), 201

    @application.route("/api/conversations", methods=["DELETE"])
    def clear_all_conversations():
        count = db.clear_all_conversations()
        return jsonify({"deleted": count})

    @application.route("/api/conversations/<conversation_id>", methods=["GET"])
    def get_conversation(conversation_id: str):
        if not _valid_id(conversation_id):
            return jsonify({"error": "Invalid conversation ID."}), 400
        conv = db.get_conversation(conversation_id)
        if not conv:
            return jsonify({"error": "Conversation not found."}), 404
        messages = db.get_messages(conversation_id)
        return jsonify({"conversation": conv, "messages": messages})

    @application.route("/api/conversations/<conversation_id>", methods=["DELETE"])
    def delete_conversation(conversation_id: str):
        if not _valid_id(conversation_id):
            return jsonify({"error": "Invalid conversation ID."}), 400
        deleted = db.delete_conversation(conversation_id)
        if not deleted:
            return jsonify({"error": "Conversation not found."}), 404
        return jsonify({"deleted": True, "id": conversation_id})

    @application.route("/api/conversations/<conversation_id>/clear", methods=["POST"])
    def clear_conversation(conversation_id: str):
        if not _valid_id(conversation_id):
            return jsonify({"error": "Invalid conversation ID."}), 400
        if not db.get_conversation(conversation_id):
            return jsonify({"error": "Conversation not found."}), 404
        removed = db.clear_conversation_messages(conversation_id)
        return jsonify({"cleared": removed})

    # ------------------------------------------------------------------
    # Chat & Regenerate
    # ------------------------------------------------------------------
    @application.route("/api/chat", methods=["POST"])
    def chat():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid JSON body."}), 400

        message = str(payload.get("message") or "")
        conversation_id = payload.get("conversation_id")
        if conversation_id and not _valid_id(str(conversation_id)):
            return jsonify({"error": "Invalid conversation ID."}), 400
        input_mode = str(payload.get("input_mode") or "text")
        use_web_search = payload.get("use_web_search")
        if not isinstance(use_web_search, bool):
            use_web_search = None

        try:
            result = chat_service.handle_chat_turn(
                message,
                conversation_id=str(conversation_id) if conversation_id else None,
                input_mode=input_mode,
                use_web_search=use_web_search,
            )
            return jsonify(result)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except ai_service.AIProviderError as exc:
            status = exc.status_code if exc.status_code in (400, 401, 403, 429, 502, 503) else 502
            return jsonify({"error": exc.message, "provider": exc.provider}), status

    @application.route("/api/chat/regenerate", methods=["POST"])
    def regenerate():
        payload = request.get_json(silent=True) or {}
        conversation_id = str(payload.get("conversation_id") or "")
        if not _valid_id(conversation_id):
            return jsonify({"error": "Valid conversation_id is required."}), 400
        use_web_search = payload.get("use_web_search")
        if not isinstance(use_web_search, bool):
            use_web_search = None

        try:
            result = chat_service.regenerate_last_reply(conversation_id, use_web_search=use_web_search)
            return jsonify(result)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except ai_service.AIProviderError as exc:
            status = exc.status_code if exc.status_code in (400, 401, 403, 429, 502, 503) else 502
            return jsonify({"error": exc.message, "provider": exc.provider}), status

    # ------------------------------------------------------------------
    # Custom Avatar Upload / Delete
    # ------------------------------------------------------------------
    @application.route("/api/avatar", methods=["POST"])
    def upload_avatar():
        if "avatar" not in request.files:
            return jsonify({"error": "Missing 'avatar' image file field."}), 400
        prefs = db.get_preferences()
        try:
            result = avatar_service.save_avatar_upload(
                request.files["avatar"],
                previous_url=str(prefs.get("avatar_url") or ""),
            )
            db.save_preferences({"avatar_url": result["avatar_url"]})
            return jsonify(result)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @application.route("/api/avatar", methods=["DELETE"])
    def delete_avatar():
        prefs = db.get_preferences()
        avatar_service.remove_avatar(str(prefs.get("avatar_url") or ""))
        db.save_preferences({"avatar_url": ""})
        return jsonify({"removed": True, "avatar_url": ""})

    # ------------------------------------------------------------------
    # Consent-Based Reference Voice Upload / Delete (Free Voice Cloning)
    # ------------------------------------------------------------------
    @application.route("/api/voice-reference", methods=["POST"])
    def upload_voice_reference():
        if "audio" not in request.files:
            return jsonify({"error": "Missing 'audio' file field."}), 400
        raw_consent = str(request.form.get("consent_confirmed", "")).strip().lower()
        consent_confirmed = raw_consent in {"1", "true", "yes", "on"}
        ref_text = str(request.form.get("ref_text") or "").strip()[:600]
        prefs = db.get_preferences()
        try:
            result = voice_clone_service.save_voice_reference(
                request.files["audio"],
                previous_url=str(prefs.get("voice_ref_url") or ""),
                consent_confirmed=consent_confirmed,
            )
            saved = db.save_preferences(
                {
                    "voice_ref_url": result["voice_ref_url"],
                    "voice_ref_name": result["voice_ref_name"],
                    "voice_ref_text": ref_text if ref_text else prefs.get("voice_ref_text", ""),
                    "voice_ref_consent": True,
                }
            )
            result["preferences"] = saved
            return jsonify(result)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @application.route("/api/voice-reference", methods=["DELETE"])
    def delete_voice_reference():
        prefs = db.get_preferences()
        voice_clone_service.remove_voice_reference(str(prefs.get("voice_ref_url") or ""))
        updates: dict[str, Any] = {
            "voice_ref_url": "",
            "voice_ref_name": "",
            "voice_ref_text": "",
            "voice_ref_consent": False,
        }
        if prefs.get("voice_engine") == "clone":
            updates["voice_engine"] = "edge"
        saved = db.save_preferences(updates)
        return jsonify({"removed": True, "preferences": saved})

    # ------------------------------------------------------------------
    # Free Neural TTS & Voice Catalog
    # ------------------------------------------------------------------
    @application.route("/api/voices", methods=["GET"])
    def get_voices():
        return jsonify(
            {
                "voices": voice_service.list_voices(),
                "edge_tts_enabled": settings.ENABLE_EDGE_TTS,
                "voice_clone_enabled": settings.ENABLE_VOICE_CLONE,
                "voice_clone_space": settings.VOICE_CLONE_SPACE,
            }
        )

    @application.route("/api/tts", methods=["POST"])
    def tts():
        payload = request.get_json(silent=True) or {}
        text = str(payload.get("text") or "").strip()
        if not text:
            return jsonify({"error": "Text is required for speech synthesis."}), 400
        engine = str(payload.get("engine") or "edge").strip().lower()
        voice_id = str(payload.get("voice_id") or "en-US-AriaNeural")
        try:
            speed = float(payload.get("speed", 1.0))
        except (TypeError, ValueError):
            speed = 1.0
        try:
            pitch = float(payload.get("pitch", 0))
        except (TypeError, ValueError):
            pitch = 0.0

        if engine == "clone":
            prefs = db.get_preferences()
            ref_path = voice_clone_service.resolve_ref_audio_path(str(prefs.get("voice_ref_url") or ""))
            if not ref_path:
                return jsonify({"error": "No reference voice clip uploaded yet.", "fallback": "edge"}), 400
            try:
                audio_bytes, mime = voice_clone_service.synthesize_cloned_speech(
                    text,
                    ref_path,
                    ref_text=str(prefs.get("voice_ref_text") or ""),
                    speed=speed,
                )
                return Response(
                    audio_bytes,
                    mimetype=mime,
                    headers={"Cache-Control": "no-store", "X-TTS-Engine": "gradio-clone"},
                )
            except ValueError as exc:
                return jsonify({"error": str(exc)}), 400
            except RuntimeError as exc:
                return jsonify({"error": str(exc), "fallback": "edge"}), 503

        try:
            audio_bytes, mime = voice_service.synthesize_speech(text, voice_id=voice_id, speed=speed, pitch=pitch)
            return Response(
                audio_bytes,
                mimetype=mime,
                headers={"Cache-Control": "no-store", "X-TTS-Engine": "edge-tts"},
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except RuntimeError as exc:
            return jsonify({"error": str(exc), "fallback": "browser"}), 503

    return application


app = create_app()

if __name__ == "__main__":
    logger.info("Starting %s on http://%s:%s", settings.APP_NAME, settings.HOST, settings.PORT)
    app.run(host=settings.HOST, port=settings.PORT, debug=settings.DEBUG)
