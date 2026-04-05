"""Utility helpers for bookmark analysis."""

from __future__ import annotations

import re
from urllib.parse import ParseResult, parse_qsl, urlencode, urlparse, urlunparse

TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#._-]*")
URL_RE = re.compile(r"https?://[^\s\]\)>'\"`]+", re.IGNORECASE)

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "with",
    "you",
    "your",
    "www",
    "com",
    "org",
    "net",
    "html",
    "php",
    "asp",
}

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "gclid",
    "fbclid",
    "mc_cid",
    "mc_eid",
    "igshid",
}


def normalize_domain(url: str) -> str:
    """Extract a normalized domain from a URL."""
    try:
        domain = urlparse(url).netloc.lower().strip()
    except Exception:
        return ""
    if domain.startswith("www."):
        return domain[4:]
    return domain


def tokenize(text: str) -> list[str]:
    """Lowercase tokenization tuned for titles, URLs, and short contexts."""
    if not text:
        return []
    lowered = text.lower()
    tokens = TOKEN_RE.findall(lowered)
    return [t for t in tokens if t not in STOPWORDS and len(t) > 1]


def canonicalize_url(url: str) -> str:
    """Normalize URL and remove known tracking parameters for dedupe/indexing."""
    if not url:
        return ""
    try:
        parsed = urlparse(url)
    except Exception:
        return url.strip()

    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]

    query_items = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in TRACKING_PARAMS
    ]
    clean_query = urlencode(query_items, doseq=True)

    clean_path = parsed.path or "/"
    if clean_path != "/" and clean_path.endswith("/"):
        clean_path = clean_path[:-1]

    rebuilt = ParseResult(
        scheme=scheme,
        netloc=netloc,
        path=clean_path,
        params="",
        query=clean_query,
        fragment="",
    )
    return urlunparse(rebuilt)


def extract_urls(text: str) -> list[str]:
    """Extract all URLs from free text."""
    if not text:
        return []
    return URL_RE.findall(text)
