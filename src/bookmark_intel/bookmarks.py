"""Brave/Chromium bookmark ingestion."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .utils import canonicalize_url, normalize_domain, tokenize

WEBKIT_EPOCH = datetime(1601, 1, 1, tzinfo=UTC)


@dataclass(slots=True)
class BookmarkRecord:
    """Normalized bookmark record for downstream processing."""

    id: str
    guid: str
    title: str
    url: str
    canonical_url: str
    domain: str
    source_root: str
    folder_path: str
    date_added_raw: str
    date_added_iso: str
    title_tokens: list[str]
    folder_tokens: list[str]
    url_tokens: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "guid": self.guid,
            "title": self.title,
            "url": self.url,
            "canonical_url": self.canonical_url,
            "domain": self.domain,
            "source_root": self.source_root,
            "folder_path": self.folder_path,
            "date_added_raw": self.date_added_raw,
            "date_added_iso": self.date_added_iso,
            "title_tokens": self.title_tokens,
            "folder_tokens": self.folder_tokens,
            "url_tokens": self.url_tokens,
        }


def webkit_timestamp_to_iso(raw: str | int | None) -> str:
    """Convert Chromium/WebKit timestamp (microseconds since 1601) to ISO-8601."""
    if raw in (None, ""):
        return ""
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return ""
    if value <= 0:
        return ""
    try:
        dt = WEBKIT_EPOCH + timedelta(microseconds=value)
    except OverflowError:
        return ""
    return dt.isoformat()


def _tokenize_url(url: str) -> list[str]:
    try:
        parsed = urlparse(url)
    except Exception:
        return tokenize(url)
    combined = " ".join([parsed.netloc, parsed.path, parsed.query, parsed.fragment])
    return tokenize(combined)


def _parse_node(
    node: dict[str, Any],
    source_root: str,
    folder_parts: list[str],
    out: list[BookmarkRecord],
) -> None:
    node_type = node.get("type", "")
    if node_type == "url":
        title = (node.get("name") or "").strip()
        url = (node.get("url") or "").strip()
        folder_path = " / ".join(folder_parts)
        record = BookmarkRecord(
            id=str(node.get("id") or ""),
            guid=str(node.get("guid") or ""),
            title=title,
            url=url,
            canonical_url=canonicalize_url(url),
            domain=normalize_domain(url),
            source_root=source_root,
            folder_path=folder_path,
            date_added_raw=str(node.get("date_added") or ""),
            date_added_iso=webkit_timestamp_to_iso(node.get("date_added")),
            title_tokens=tokenize(title),
            folder_tokens=tokenize(folder_path),
            url_tokens=_tokenize_url(url),
        )
        out.append(record)
        return

    if node_type != "folder":
        return

    folder_name = (node.get("name") or "").strip()
    next_parts = folder_parts + ([folder_name] if folder_name else [])
    for child in node.get("children", []):
        if isinstance(child, dict):
            _parse_node(
                node=child,
                source_root=source_root,
                folder_parts=next_parts,
                out=out,
            )


def load_brave_bookmarks(bookmarks_file: Path) -> list[BookmarkRecord]:
    """Parse Brave/Chromium Bookmarks JSON into normalized records."""
    if not bookmarks_file.exists():
        raise FileNotFoundError(f"Bookmarks file not found: {bookmarks_file}")

    payload = json.loads(bookmarks_file.read_text(encoding="utf-8"))
    roots = payload.get("roots")
    if not isinstance(roots, dict):
        raise ValueError("Invalid bookmarks payload: expected `roots` object.")

    records: list[BookmarkRecord] = []
    for root_name, root_node in roots.items():
        if isinstance(root_node, dict):
            _parse_node(root_node, source_root=root_name, folder_parts=[], out=records)
    return records


def deduplicate_bookmarks(records: list[BookmarkRecord]) -> list[BookmarkRecord]:
    """Keep the newest bookmark for each canonical URL."""
    by_url: dict[str, BookmarkRecord] = {}
    for record in records:
        key = record.canonical_url or record.url
        if not key:
            continue
        prev = by_url.get(key)
        if prev is None:
            by_url[key] = record
            continue
        if record.date_added_raw > prev.date_added_raw:
            by_url[key] = record
    return list(by_url.values())
