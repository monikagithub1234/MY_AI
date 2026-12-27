"""Free live web search service (no API key required) using ddgs + Wikipedia fallback."""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import urlparse

import requests

from config.settings import settings

logger = logging.getLogger(__name__)

_TIME_SENSITIVE_PATTERNS = re.compile(
    r"\b("
    r"today|yesterday|tonight|this week|this month|this year|latest|recent|recently|"
    r"news|current|currently|right now|live|update|updates|score|match|price|"
    r"stock|weather|election|president|prime minister|ceo|released|release date|"
    r"202[5-9]|203\d|who won|breaking|trending|nowadays"
    r")\b",
    re.IGNORECASE,
)


def needs_live_search(query: str, mode: str = "auto") -> bool:
    if not settings.ENABLE_WEB_SEARCH:
        return False
    clean_mode = (mode or "auto").lower()
    if clean_mode == "off":
        return False
    if clean_mode == "always":
        return True
    return bool(_TIME_SENSITIVE_PATTERNS.search(query or ""))


def _extract_domain(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def _search_ddgs(query: str, max_results: int) -> list[dict[str, Any]]:
    try:
        from ddgs import DDGS  # type: ignore
    except ImportError:
        try:
            from duckduckgo_search import DDGS  # type: ignore
        except ImportError:
            return []

    results: list[dict[str, Any]] = []
    try:
        with DDGS() as ddgs:
            raw = list(ddgs.text(query, max_results=max_results))
        for item in raw:
            url = str(item.get("href") or item.get("url") or "").strip()
            title = str(item.get("title") or "").strip()
            snippet = str(item.get("body") or item.get("snippet") or "").strip()
            if not url or not title:
                continue
            results.append(
                {
                    "title": title[:160],
                    "url": url,
                    "snippet": snippet[:340],
                    "domain": _extract_domain(url),
                    "source_type": "web",
                }
            )
    except Exception as exc:
        logger.warning("DuckDuckGo search failed for '%s': %s", query[:60], exc)
    return results


def _search_wikipedia(query: str, max_results: int = 3) -> list[dict[str, Any]]:
    """Zero-key public Wikipedia REST search fallback."""
    headers = {"User-Agent": "MY-AI-Assistant/1.0 (personal-assistant; free-tier)"}
    results: list[dict[str, Any]] = []
    try:
        resp = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": max_results,
                "format": "json",
            },
            headers=headers,
            timeout=10,
        )
        if resp.status_code != 200:
            return []
        hits = resp.json().get("query", {}).get("search", [])
        for hit in hits:
            title = str(hit.get("title") or "").strip()
            raw_snippet = str(hit.get("snippet") or "")
            snippet = re.sub(r"<[^>]+>", "", raw_snippet).strip()
            if not title:
                continue
            page_url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
            results.append(
                {
                    "title": title,
                    "url": page_url,
                    "snippet": snippet[:340],
                    "domain": "en.wikipedia.org",
                    "source_type": "wikipedia",
                }
            )
    except Exception as exc:
        logger.warning("Wikipedia fallback failed for '%s': %s", query[:60], exc)
    return results


def search_web(query: str, max_results: int | None = None) -> list[dict[str, Any]]:
    clean_query = (query or "").strip()
    if not clean_query or not settings.ENABLE_WEB_SEARCH:
        return []
    limit = max_results or settings.WEB_SEARCH_MAX_RESULTS
    results = _search_ddgs(clean_query, limit)
    if not results:
        results = _search_wikipedia(clean_query, min(limit, 3))
    return results[:limit]


def format_search_context(sources: list[dict[str, Any]]) -> str:
    if not sources:
        return ""
    lines = ["VERIFIED LIVE WEB SOURCES (fetched just now; cite [1], [2], etc. when used):"]
    for idx, src in enumerate(sources, start=1):
        lines.append(
            f"[{idx}] {src.get('title', '')} ({src.get('domain', 'web')})\n"
            f"    Snippet: {src.get('snippet', '')}\n"
            f"    URL: {src.get('url', '')}"
        )
    lines.append(
        "Clearly distinguish facts verified by these live web sources from your general AI model knowledge. "
        "If the snippets do not answer the question, state that uncertainty honestly."
    )
    return "\n".join(lines)
