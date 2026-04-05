"""Logseq note ingestion and URL overlap helpers."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .taxonomy import Taxonomy
from .utils import canonicalize_url, extract_urls, tokenize


@dataclass(slots=True)
class UrlReference:
    """One URL mention inside a Logseq file."""

    file: str
    line_number: int
    context: str

    def to_dict(self) -> dict[str, str | int]:
        return {
            "file": self.file,
            "line_number": self.line_number,
            "context": self.context,
        }


def build_logseq_url_index(logseq_dir: Path) -> dict[str, list[UrlReference]]:
    """Build URL -> list of Logseq references index from markdown files."""
    if not logseq_dir.exists():
        raise FileNotFoundError(f"Logseq directory not found: {logseq_dir}")
    if not logseq_dir.is_dir():
        raise ValueError(f"Logseq path is not a directory: {logseq_dir}")

    index: dict[str, list[UrlReference]] = defaultdict(list)
    markdown_files = sorted(logseq_dir.rglob("*.md"))
    for md_file in markdown_files:
        rel = str(md_file.relative_to(logseq_dir))
        try:
            lines = md_file.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            lines = md_file.read_text(encoding="utf-8", errors="ignore").splitlines()

        for idx, line in enumerate(lines, start=1):
            for found_url in extract_urls(line):
                canonical = canonicalize_url(found_url)
                if not canonical:
                    continue
                index[canonical].append(
                    UrlReference(file=rel, line_number=idx, context=line.strip())
                )

    return dict(index)


def build_note_topic_hints(
    url_index: dict[str, list[UrlReference]],
    taxonomy: Taxonomy,
) -> dict[str, dict[str, float]]:
    """Infer topic hints from note context around each referenced URL."""
    hints: dict[str, dict[str, float]] = {}
    for url, refs in url_index.items():
        counter: Counter[str] = Counter()
        for ref in refs:
            context_tokens = set(tokenize(ref.context))
            for category in taxonomy.categories:
                if category.id == taxonomy.uncategorized_id:
                    continue
                overlap = len(context_tokens.intersection(category.keyword_tokens))
                if overlap:
                    # Context overlap is intentionally low-weight and additive.
                    counter[category.id] += overlap * 1.2
        if counter:
            hints[url] = {k: round(v, 3) for k, v in counter.items()}
    return hints
