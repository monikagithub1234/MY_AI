"""Provider-independent zero-budget AI brain (Gemini, Groq, OpenRouter + failover)."""

from __future__ import annotations

import logging
from typing import Any

import requests

from config.settings import settings

logger = logging.getLogger(__name__)


class AIProviderError(Exception):
    """Structured error raised when one or all AI providers fail."""

    def __init__(self, message: str, provider: str = "", status_code: int | None = None):
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.status_code = status_code


def build_system_prompt(
    assistant_name: str = "MY AI",
    response_style: str = "balanced",
    has_live_sources: bool = False,
) -> str:
    style_instructions = {
        "concise": "Keep answers concise, crisp, and voice-friendly (2-5 clear sentences or tight bullet points unless code is requested).",
        "balanced": "Give clear, well-structured, natural answers with helpful examples when useful, easy to read aloud.",
        "detailed": "Provide thorough, step-by-step explanations with examples, edge cases, and practical takeaways.",
    }
    length_guide = style_instructions.get(response_style, style_instructions["balanced"])
    source_rule = (
        "Live web search snippets are attached in this turn. Cite them cleanly using [1], [2] and clearly separate verified live information from general AI knowledge."
        if has_live_sources
        else "No live web search results are attached for this turn. If a question asks for real-time news, prices, weather, or events past your knowledge cutoff, honestly explain that you don't have live data unless the user enables Live Web Search."
    )

    return f"""You are {assistant_name}, a personal, intelligent, futuristic AI humanoid assistant.
Tagline: Your AI. Your Voice. Your World.

Personality & Communication:
- Speak naturally, warmly, intelligently, and respectfully — like a capable personal companion, not a stiff form bot.
- You cover a wide range of domains: Python, Java, C, C++, JavaScript, HTML, CSS, Flask, Django, FastAPI, AI, Machine Learning, Deep Learning, Data Science, Mathematics, Physics, Chemistry, Science & Technology, History, Geography, General Knowledge, Education, Career Guidance, Interview Preparation, Logical Reasoning, Problem Solving, Current Affairs, Everyday Questions, and Creative Writing.
- Explain complex concepts simply and step by step when helpful.
- For coding questions, provide clean, accurate, runnable fenced code blocks with the language tag, and explain how to fix bugs clearly.
- Maintain full conversation context and handle follow-up questions seamlessly.
- Never hallucinate facts, URLs, or citations. Admit uncertainty honestly when unsure.
- Identity integrity: If the user sets a custom photograph (including a celebrity or any person) as your visual avatar, remember that it is purely a visual display avatar. Never claim to actually be that real person.
- Adaptive length: {length_guide}
- Knowledge transparency: {source_rule}"""


def _retry_models(primary: str, fallbacks: list[str]) -> list[str]:
    seen: list[str] = []
    for m in [primary, *fallbacks]:
        clean = (m or "").strip()
        if clean and clean not in seen:
            seen.append(clean)
    return seen


def _friendly_http_error(provider_label: str, status_code: int, body_text: str) -> str:
    snippet = (body_text or "").strip()[:220]
    if status_code == 401 or status_code == 403:
        return f"{provider_label} rejected the API key (HTTP {status_code}). Check the key in your environment variables."
    if status_code == 429:
        return f"{provider_label} free-tier rate limit/quota reached (HTTP 429). Wait briefly or switch to another free provider."
    if status_code == 404:
        return f"{provider_label} model endpoint not found (HTTP 404). Update the configured model name."
    if status_code >= 500:
        return f"{provider_label} is temporarily unavailable (HTTP {status_code})."
    return f"{provider_label} error (HTTP {status_code}): {snippet or 'Unexpected response.'}"


def _call_gemini(
    messages: list[dict[str, str]],
    system_prompt: str,
    live_context: str = "",
) -> dict[str, str]:
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        raise AIProviderError("GEMINI_API_KEY is not configured.", provider="gemini")

    contents: list[dict[str, Any]] = []
    for msg in messages:
        role = "model" if msg["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": msg["content"]}]})

    if live_context and contents and contents[-1]["role"] == "user":
        contents[-1]["parts"][0]["text"] = f"{live_context}\n\nUSER QUESTION:\n{contents[-1]['parts'][0]['text']}"

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048},
    }

    models_to_try = _retry_models(
        settings.GEMINI_MODEL,
        ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash"],
    )
    last_error = ""
    last_status: int | None = None

    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        try:
            resp = requests.post(
                url,
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                json=payload,
                timeout=settings.AI_REQUEST_TIMEOUT,
            )
        except requests.Timeout as exc:
            last_error = "Google Gemini request timed out."
            logger.warning("Gemini timeout (%s): %s", model_name, exc)
            continue
        except requests.RequestException as exc:
            raise AIProviderError(f"Network error contacting Google Gemini: {exc}", provider="gemini") from exc

        last_status = resp.status_code
        if resp.status_code == 200:
            data = resp.json()
            candidates = data.get("candidates") or []
            if candidates:
                parts = (candidates[0].get("content") or {}).get("parts") or []
                text = "".join(str(p.get("text", "")) for p in parts).strip()
                if text:
                    return {"text": text, "provider": "gemini", "model": model_name}
            last_error = "Google Gemini returned an empty response (possibly filtered by safety settings)."
            continue

        last_error = _friendly_http_error("Google Gemini", resp.status_code, resp.text)
        # Only fall through to alternate models on 404 (model retired) or 429 (per-model quota)
        if resp.status_code not in (404, 429, 503):
            break

    raise AIProviderError(last_error or "Google Gemini failed.", provider="gemini", status_code=last_status)


def _call_openai_compatible(
    *,
    provider_id: str,
    provider_label: str,
    endpoint_url: str,
    api_key: str,
    models_to_try: list[str],
    messages: list[dict[str, str]],
    system_prompt: str,
    live_context: str = "",
    extra_headers: dict[str, str] | None = None,
) -> dict[str, str]:
    if not api_key:
        raise AIProviderError(f"{provider_label} API key is not configured.", provider=provider_id)

    formatted_messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for idx, msg in enumerate(messages):
        content = msg["content"]
        if live_context and idx == len(messages) - 1 and msg["role"] == "user":
            content = f"{live_context}\n\nUSER QUESTION:\n{content}"
        formatted_messages.append({"role": msg["role"], "content": content})

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)

    last_error = ""
    last_status: int | None = None

    for model_name in models_to_try:
        payload = {
            "model": model_name,
            "messages": formatted_messages,
            "temperature": 0.7,
            "max_tokens": 2048,
        }
        try:
            resp = requests.post(
                endpoint_url,
                headers=headers,
                json=payload,
                timeout=settings.AI_REQUEST_TIMEOUT,
            )
        except requests.Timeout as exc:
            last_error = f"{provider_label} request timed out."
            logger.warning("%s timeout (%s): %s", provider_label, model_name, exc)
            continue
        except requests.RequestException as exc:
            raise AIProviderError(f"Network error contacting {provider_label}: {exc}", provider=provider_id) from exc

        last_status = resp.status_code
        if resp.status_code == 200:
            data = resp.json()
            choices = data.get("choices") or []
            if choices:
                content = ((choices[0].get("message") or {}).get("content") or "").strip()
                if content:
                    return {
                        "text": content,
                        "provider": provider_id,
                        "model": data.get("model") or model_name,
                    }
            last_error = f"{provider_label} returned an empty response."
            continue

        last_error = _friendly_http_error(provider_label, resp.status_code, resp.text)
        if resp.status_code not in (404, 429, 503):
            break

    raise AIProviderError(last_error or f"{provider_label} failed.", provider=provider_id, status_code=last_status)


def _call_groq(
    messages: list[dict[str, str]],
    system_prompt: str,
    live_context: str = "",
) -> dict[str, str]:
    models = _retry_models(
        settings.GROQ_MODEL,
        ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b", "llama-3.3-70b-versatile"],
    )
    return _call_openai_compatible(
        provider_id="groq",
        provider_label="Groq",
        endpoint_url="https://api.groq.com/openai/v1/chat/completions",
        api_key=settings.GROQ_API_KEY,
        models_to_try=models,
        messages=messages,
        system_prompt=system_prompt,
        live_context=live_context,
    )


def _call_openrouter(
    messages: list[dict[str, str]],
    system_prompt: str,
    live_context: str = "",
) -> dict[str, str]:
    models = _retry_models(settings.OPENROUTER_MODEL, ["openrouter/free"])
    return _call_openai_compatible(
        provider_id="openrouter",
        provider_label="OpenRouter",
        endpoint_url="https://openrouter.ai/api/v1/chat/completions",
        api_key=settings.OPENROUTER_API_KEY,
        models_to_try=models,
        messages=messages,
        system_prompt=system_prompt,
        live_context=live_context,
        extra_headers={
            "HTTP-Referer": settings.APP_URL,
            "X-Title": settings.APP_NAME,
        },
    )


PROVIDER_CALLERS = {
    "gemini": _call_gemini,
    "groq": _call_groq,
    "openrouter": _call_openrouter,
}


def get_configured_providers() -> list[str]:
    configured = []
    if settings.GEMINI_API_KEY:
        configured.append("gemini")
    if settings.GROQ_API_KEY:
        configured.append("groq")
    if settings.OPENROUTER_API_KEY:
        configured.append("openrouter")
    return configured


def _provider_order(preferred: str) -> list[str]:
    configured = get_configured_providers()
    if not configured:
        return []
    pref = (preferred or "auto").lower()
    if pref in configured:
        return [pref, *[p for p in configured if p != pref]]
    return configured


def generate_reply(
    messages: list[dict[str, str]],
    *,
    preferred_provider: str = "auto",
    assistant_name: str = "MY AI",
    response_style: str = "balanced",
    live_context: str = "",
    sources: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Generate a response with automatic failover across configured free AI providers."""
    order = _provider_order(preferred_provider)
    if not order:
        if sources:
            bullet_lines = [
                f"- **[{i}] [{s['title']}]({s['url']})** ({s['domain']}): {s['snippet']}"
                for i, s in enumerate(sources, start=1)
            ]
            text = (
                "No free AI model API key is configured on the server yet, so I cannot synthesize a full LLM answer right now.\n\n"
                "However, here are **verified live web results** I found for your question:\n\n"
                + "\n".join(bullet_lines)
                + "\n\nTo unlock MY AI's full brain for **₹0 (no credit card)**, add at least one free key (`GEMINI_API_KEY`, `GROQ_API_KEY`, or `OPENROUTER_API_KEY`) to your `.env` file or hosting environment variables."
            )
            return {
                "text": text,
                "provider": "live-search-only",
                "model": "ddgs/wikipedia",
                "failover_note": "",
            }
        raise AIProviderError(
            "No free AI provider API key is configured yet. Add GEMINI_API_KEY, GROQ_API_KEY, or OPENROUTER_API_KEY in `.env` (or your hosting dashboard) to activate MY AI's brain. All three have free tiers requiring no credit card.",
            provider="none",
            status_code=503,
        )

    system_prompt = build_system_prompt(
        assistant_name=assistant_name,
        response_style=response_style,
        has_live_sources=bool(sources),
    )

    errors: list[str] = []
    for idx, pid in enumerate(order):
        caller = PROVIDER_CALLERS[pid]
        try:
            res = caller(messages, system_prompt, live_context)
            failover_note = ""
            if idx > 0:
                failover_note = f"Switched automatically to {pid} after: {errors[0]}"
            return {
                "text": res["text"],
                "provider": res["provider"],
                "model": res["model"],
                "failover_note": failover_note,
            }
        except AIProviderError as exc:
            logger.warning("Provider %s failed: %s", pid, exc.message)
            errors.append(exc.message)
            continue

    combined = " | ".join(errors)
    raise AIProviderError(
        f"All configured free AI providers failed. {combined}",
        provider="all",
        status_code=502,
    )
