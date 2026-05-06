"""`web_fetch` and `web_search` — read-only web access."""

from __future__ import annotations

import re
import urllib.parse
from typing import Any

import html2text
import httpx

from .registry import ToolContext, register

USER_AGENT = "Mozilla/5.0 (Myu-Agent; +https://github.com/myu-agent) Safari/537.36"

# ---- web_fetch -------------------------------------------------------------

FETCH_SCHEMA = {
    "name": "web_fetch",
    "description": "Fetch a URL and return the page body as Markdown (HTML is converted and stripped). Truncated to ~12000 chars.",
    "parameters": {
        "type": "object",
        "properties": {
            "url": {"type": "string"},
            "max_chars": {"type": "integer", "default": 12000},
        },
        "required": ["url"],
    },
}


def _fetch(args: dict[str, Any], ctx: ToolContext) -> str:
    url = args["url"]
    max_chars = int(args.get("max_chars", 12000))
    try:
        with httpx.Client(follow_redirects=True, timeout=20, headers={"User-Agent": USER_AGENT}) as client:
            resp = client.get(url)
    except Exception as e:  # noqa: BLE001
        return f"[error] {type(e).__name__}: {e}"

    content_type = resp.headers.get("content-type", "")
    body = resp.text
    if "html" in content_type or body.lstrip().startswith("<"):
        h = html2text.HTML2Text()
        h.ignore_images = True
        h.ignore_emphasis = True
        h.body_width = 0
        body = h.handle(body)
    body = body.strip()
    truncated = body[:max_chars]
    suffix = f"\n\n[truncated {len(body) - max_chars} chars]" if len(body) > max_chars else ""
    return f"[{resp.status_code}] {resp.url}\n\n{truncated}{suffix}"


register("web_fetch", FETCH_SCHEMA, _fetch)


# ---- web_search ------------------------------------------------------------

SEARCH_SCHEMA = {
    "name": "web_search",
    "description": "Search the web via DuckDuckGo HTML. Returns up to `num_results` links with titles and snippets.",
    "parameters": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "num_results": {"type": "integer", "default": 5},
        },
        "required": ["query"],
    },
}

_DDG_RESULT = re.compile(
    r'<a[^>]*class="result__a"[^>]*href="(?P<url>[^"]+)"[^>]*>(?P<title>.*?)</a>'
    r'.*?<a[^>]*class="result__snippet"[^>]*>(?P<snippet>.*?)</a>',
    re.DOTALL,
)
_TAG = re.compile(r"<[^>]+>")
_AMP = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&nbsp;": " "}


def _strip(s: str) -> str:
    s = _TAG.sub("", s)
    for k, v in _AMP.items():
        s = s.replace(k, v)
    return s.strip()


def _unwrap_ddg(url: str) -> str:
    """DDG html results wrap external URLs in /l/?uddg=<encoded>."""
    if "duckduckgo.com/l/" in url or url.startswith("/l/"):
        q = urllib.parse.urlparse(url).query
        params = urllib.parse.parse_qs(q)
        if "uddg" in params:
            return urllib.parse.unquote(params["uddg"][0])
    return url


def _search(args: dict[str, Any], ctx: ToolContext) -> str:
    query = args["query"]
    n = max(1, min(int(args.get("num_results", 5)), 15))
    try:
        with httpx.Client(follow_redirects=True, timeout=20, headers={"User-Agent": USER_AGENT}) as client:
            resp = client.post("https://html.duckduckgo.com/html/", data={"q": query})
    except Exception as e:  # noqa: BLE001
        return f"[error] {type(e).__name__}: {e}"

    results = []
    for m in _DDG_RESULT.finditer(resp.text):
        url = _unwrap_ddg(m.group("url"))
        title = _strip(m.group("title"))
        snippet = _strip(m.group("snippet"))
        results.append(f"{len(results) + 1}. {title}\n   {url}\n   {snippet}")
        if len(results) >= n:
            break
    if not results:
        return f"[no results for: {query}]"
    return "\n\n".join(results)


register("web_search", SEARCH_SCHEMA, _search)
