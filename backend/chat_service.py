"""Chat orchestration service tying together DB persistence, web search, and AI generation."""

from __future__ import annotations

from typing import Any

from backend import ai_service, search_service
from config.settings import settings
from database import db


def _auto_title(text: str) -> str:
    clean = " ".join((text or "").strip().split())
    if not clean:
        return "New Conversation"
    if len(clean) <= 52:
        return clean
    return clean[:49].rstrip(" ,.;:-") + "..."


def _build_context(history: list[dict[str, Any]]) -> list[dict[str, str]]:
    trimmed = history[-settings.MAX_CONTEXT_MESSAGES :]
    return [
        {"role": m["role"], "content": m["content"]}
        for m in trimmed
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]


def handle_chat_turn(
    message: str,
    *,
    conversation_id: str | None = None,
    input_mode: str = "text",
    use_web_search: bool | None = None,
) -> dict[str, Any]:
    clean_message = (message or "").strip()
    if not clean_message:
        raise ValueError("Message cannot be empty.")
    if len(clean_message) > settings.MAX_MESSAGE_CHARS:
        raise ValueError(f"Message is too long (maximum {settings.MAX_MESSAGE_CHARS} characters).")

    prefs = db.get_preferences()

    # Ensure conversation exists
    conv = db.get_conversation(conversation_id) if conversation_id else None
    created_new = False
    if not conv:
        conv = db.create_conversation(title=_auto_title(clean_message))
        created_new = True
    cid = conv["id"]

    existing_messages = db.get_messages(cid, limit=settings.MAX_CONTEXT_MESSAGES + 4)
    if not existing_messages and not created_new and conv.get("title") == "New Conversation":
        db.update_conversation_title(cid, _auto_title(clean_message))
        conv["title"] = _auto_title(clean_message)

    user_msg = db.add_message(
        cid,
        role="user",
        content=clean_message,
        input_mode="voice" if input_mode == "voice" else "text",
    )

    # Decide live web search
    web_mode = prefs.get("web_search_mode", "auto")
    if use_web_search is True:
        should_search = settings.ENABLE_WEB_SEARCH
    elif use_web_search is False:
        should_search = False
    else:
        should_search = search_service.needs_live_search(clean_message, web_mode)

    sources: list[dict[str, Any]] = []
    live_context = ""
    if should_search:
        sources = search_service.search_web(clean_message)
        live_context = search_service.format_search_context(sources)

    context_messages = _build_context([*existing_messages, user_msg])

    try:
        reply = ai_service.generate_reply(
            context_messages,
            preferred_provider=str(prefs.get("ai_provider", "auto")),
            assistant_name=str(prefs.get("assistant_name", settings.APP_NAME)),
            response_style=str(prefs.get("response_style", "balanced")),
            live_context=live_context,
            sources=sources,
        )
    except Exception:
        # Remove the unanswered user prompt so retrying doesn't create duplicates
        with db.get_db() as conn:
            conn.execute("DELETE FROM messages WHERE id = ?", (user_msg["id"],))
        raise

    assistant_msg = db.add_message(
        cid,
        role="assistant",
        content=reply["text"],
        provider=reply.get("provider", ""),
        model=reply.get("model", ""),
        sources=sources,
        input_mode="text",
    )

    return {
        "conversation": db.get_conversation(cid) or conv,
        "user_message": user_msg,
        "assistant_message": assistant_msg,
        "sources": sources,
        "web_search_used": bool(sources),
        "failover_note": reply.get("failover_note", ""),
    }


def regenerate_last_reply(conversation_id: str, use_web_search: bool | None = None) -> dict[str, Any]:
    conv = db.get_conversation(conversation_id)
    if not conv:
        raise ValueError("Conversation not found.")

    db.delete_last_assistant_message(conversation_id)
    history = db.get_messages(conversation_id, limit=settings.MAX_CONTEXT_MESSAGES + 4)
    if not history:
        raise ValueError("No message found to regenerate.")

    last_user = next((m for m in reversed(history) if m["role"] == "user"), None)
    if not last_user:
        raise ValueError("No user prompt found to regenerate.")

    prefs = db.get_preferences()
    web_mode = prefs.get("web_search_mode", "auto")
    should_search = (
        settings.ENABLE_WEB_SEARCH
        if use_web_search is True
        else False
        if use_web_search is False
        else search_service.needs_live_search(last_user["content"], web_mode)
    )
    sources = search_service.search_web(last_user["content"]) if should_search else []
    live_context = search_service.format_search_context(sources)

    reply = ai_service.generate_reply(
        _build_context(history),
        preferred_provider=str(prefs.get("ai_provider", "auto")),
        assistant_name=str(prefs.get("assistant_name", settings.APP_NAME)),
        response_style=str(prefs.get("response_style", "balanced")),
        live_context=live_context,
        sources=sources,
    )

    assistant_msg = db.add_message(
        conversation_id,
        role="assistant",
        content=reply["text"],
        provider=reply.get("provider", ""),
        model=reply.get("model", ""),
        sources=sources,
    )
    return {
        "conversation": db.get_conversation(conversation_id) or conv,
        "assistant_message": assistant_msg,
        "sources": sources,
        "web_search_used": bool(sources),
        "failover_note": reply.get("failover_note", ""),
    }
