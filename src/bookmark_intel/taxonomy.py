"""Taxonomy loading and preprocessing."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .utils import tokenize


@dataclass(slots=True)
class CategorySpec:
    """Pre-processed category for fast scoring."""

    id: str
    label: str
    description: str
    keyword_tokens: set[str]
    url_tokens: set[str]
    domains: set[str]
    phrase_keywords: set[str]


@dataclass(slots=True)
class Taxonomy:
    """Normalized taxonomy model."""

    raw: dict[str, Any]
    categories: list[CategorySpec]
    min_score: float
    secondary_ratio: float
    max_secondary: int
    logseq_boost_multiplier: float
    uncategorized_id: str = "uncategorized"

    def category_map(self) -> dict[str, CategorySpec]:
        return {c.id: c for c in self.categories}


def _default_taxonomy_path() -> Path:
    return Path(__file__).with_name("default_taxonomy.json")


def _normalize_phrase(phrase: str) -> str:
    return " ".join(tokenize(phrase))


def _to_token_set(values: list[str]) -> set[str]:
    items: set[str] = set()
    for value in values:
        items.update(tokenize(value))
    return items


def load_taxonomy(custom_taxonomy: Path | None = None) -> Taxonomy:
    """Load taxonomy from disk and produce optimized category specs."""
    taxonomy_path = custom_taxonomy or _default_taxonomy_path()
    if not taxonomy_path.exists():
        raise FileNotFoundError(f"Taxonomy file not found: {taxonomy_path}")

    raw: dict[str, Any] = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    categories_raw = raw.get("categories", [])
    if not isinstance(categories_raw, list) or not categories_raw:
        raise ValueError("Taxonomy must contain a non-empty `categories` list.")

    categories: list[CategorySpec] = []
    for item in categories_raw:
        if not isinstance(item, dict):
            continue
        cat_id = str(item.get("id") or "").strip()
        if not cat_id:
            continue
        keywords = [str(v) for v in item.get("keywords", []) if isinstance(v, str)]
        url_keywords = [
            str(v) for v in item.get("url_keywords", []) if isinstance(v, str)
        ]
        domains = [str(v).lower().strip() for v in item.get("domains", [])]
        phrase_keywords = {_normalize_phrase(v) for v in keywords if " " in v}
        categories.append(
            CategorySpec(
                id=cat_id,
                label=str(item.get("label") or cat_id),
                description=str(item.get("description") or ""),
                keyword_tokens=_to_token_set(keywords),
                url_tokens=_to_token_set(url_keywords),
                domains={d for d in domains if d},
                phrase_keywords={p for p in phrase_keywords if p},
            )
        )

    config = raw.get("classification", {})
    min_score = float(config.get("min_score", 2.0))
    secondary_ratio = float(config.get("secondary_ratio", 0.65))
    max_secondary = int(config.get("max_secondary", 2))
    logseq_boost_multiplier = float(config.get("logseq_boost_multiplier", 0.6))

    return Taxonomy(
        raw=raw,
        categories=categories,
        min_score=min_score,
        secondary_ratio=secondary_ratio,
        max_secondary=max_secondary,
        logseq_boost_multiplier=logseq_boost_multiplier,
    )
