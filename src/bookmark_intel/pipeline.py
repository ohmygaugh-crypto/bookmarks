"""End-to-end analysis pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .bookmarks import BookmarkRecord, deduplicate_bookmarks, load_brave_bookmarks
from .classifier import TopicClassifier
from .exporters import write_csv, write_json, write_topic_summary_markdown
from .logseq import build_logseq_url_index, build_note_topic_hints
from .taxonomy import Taxonomy, load_taxonomy


@dataclass(slots=True)
class AnalysisResult:
    """Metadata about one analysis run."""

    output_dir: Path
    input_bookmark_count: int
    analyzed_bookmark_count: int
    deduplicated: bool
    with_logseq: bool
    files: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_dir": str(self.output_dir),
            "input_bookmark_count": self.input_bookmark_count,
            "analyzed_bookmark_count": self.analyzed_bookmark_count,
            "deduplicated": self.deduplicated,
            "with_logseq": self.with_logseq,
            "files": self.files,
        }


def _build_row(
    bookmark: BookmarkRecord,
    classification: dict[str, Any],
    taxonomy: Taxonomy,
    note_refs: list[dict[str, Any]],
) -> dict[str, Any]:
    category_map = taxonomy.category_map()
    topic_id = classification["primary_topic"]
    topic_label = category_map.get(topic_id).label if topic_id in category_map else topic_id
    secondary_topics: list[str] = classification["secondary_topics"]
    secondary_labels = [
        category_map.get(topic).label if topic in category_map else topic
        for topic in secondary_topics
    ]
    files = sorted({str(ref.get("file", "")) for ref in note_refs if ref.get("file")})
    return {
        "id": bookmark.id,
        "guid": bookmark.guid,
        "title": bookmark.title,
        "url": bookmark.url,
        "canonical_url": bookmark.canonical_url,
        "domain": bookmark.domain,
        "source_root": bookmark.source_root,
        "folder_path": bookmark.folder_path,
        "date_added_iso": bookmark.date_added_iso,
        "primary_topic": topic_id,
        "primary_topic_label": topic_label,
        "secondary_topics": "|".join(secondary_topics),
        "secondary_topic_labels": "|".join(secondary_labels),
        "confidence": classification["confidence"],
        "matched_terms": "; ".join(
            f"{k}: {', '.join(v)}" for k, v in sorted(classification["matched_terms"].items())
        ),
        "scores": "; ".join(
            f"{k}:{v}" for k, v in sorted(classification["scores"].items(), key=lambda x: -x[1])
        ),
        "note_reference_count": len(note_refs),
        "note_reference_files": "|".join(files),
        "project_tag": "",
        "why_important": "",
        "next_action": "",
    }


def run_analysis(
    bookmarks_file: Path,
    output_dir: Path,
    taxonomy_file: Path | None = None,
    logseq_dir: Path | None = None,
    keep_duplicates: bool = False,
    low_confidence_threshold: float = 0.52,
) -> AnalysisResult:
    """Run full bookmark categorization and artifact generation."""
    output_dir.mkdir(parents=True, exist_ok=True)

    taxonomy = load_taxonomy(taxonomy_file)
    classifier = TopicClassifier(taxonomy)
    records = load_brave_bookmarks(bookmarks_file)
    input_count = len(records)
    if not keep_duplicates:
        records = deduplicate_bookmarks(records)

    logseq_url_index: dict[str, list[dict[str, Any]]] = {}
    logseq_hints: dict[str, dict[str, float]] = {}
    if logseq_dir is not None:
        refs = build_logseq_url_index(logseq_dir)
        # Convert dataclass instances to dicts for JSON/CSV compatibility.
        logseq_url_index = {
            url: [entry.to_dict() for entry in entries] for url, entries in refs.items()
        }
        logseq_hints = build_note_topic_hints(refs, taxonomy)

    rows: list[dict[str, Any]] = []
    for record in records:
        note_refs = logseq_url_index.get(record.canonical_url, [])
        note_hints = logseq_hints.get(record.canonical_url, {})
        classification = classifier.classify(record, note_topic_hints=note_hints).to_dict()
        rows.append(_build_row(record, classification, taxonomy, note_refs))

    rows.sort(
        key=lambda r: (
            r.get("primary_topic", ""),
            -float(r.get("confidence", 0)),
            r.get("title", "").lower(),
        )
    )

    review_rows = [
        row
        for row in rows
        if (
            row.get("primary_topic") == taxonomy.uncategorized_id
            or float(row.get("confidence", 0)) < low_confidence_threshold
        )
    ]

    enriched_csv = output_dir / "bookmarks_enriched.csv"
    enriched_json = output_dir / "bookmarks_enriched.json"
    queue_csv = output_dir / "second_pass_tagging_queue.csv"
    low_confidence_csv = output_dir / "low_confidence_review.csv"
    summary_md = output_dir / "topic_summary.md"
    metadata_json = output_dir / "run_metadata.json"

    common_fields = [
        "id",
        "guid",
        "title",
        "url",
        "canonical_url",
        "domain",
        "source_root",
        "folder_path",
        "date_added_iso",
        "primary_topic",
        "primary_topic_label",
        "secondary_topics",
        "secondary_topic_labels",
        "confidence",
        "scores",
        "matched_terms",
        "note_reference_count",
        "note_reference_files",
        "project_tag",
        "why_important",
        "next_action",
    ]
    write_csv(enriched_csv, rows, common_fields)
    write_json(enriched_json, rows)
    write_csv(queue_csv, rows, common_fields)
    write_csv(low_confidence_csv, review_rows, common_fields)
    write_topic_summary_markdown(
        summary_md,
        rows,
        category_labels={c.id: c.label for c in taxonomy.categories},
    )
    metadata = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "bookmarks_file": str(bookmarks_file),
        "taxonomy_file": str(taxonomy_file) if taxonomy_file else "default_taxonomy.json",
        "logseq_dir": str(logseq_dir) if logseq_dir else "",
        "input_bookmark_count": input_count,
        "analyzed_bookmark_count": len(rows),
        "deduplicated": not keep_duplicates,
        "low_confidence_threshold": low_confidence_threshold,
        "logseq_reference_urls": len(logseq_url_index),
        "files": {
            "bookmarks_enriched_csv": str(enriched_csv),
            "bookmarks_enriched_json": str(enriched_json),
            "second_pass_tagging_queue_csv": str(queue_csv),
            "low_confidence_review_csv": str(low_confidence_csv),
            "topic_summary_markdown": str(summary_md),
        },
    }
    write_json(metadata_json, metadata)

    files = {
        "bookmarks_enriched_csv": str(enriched_csv),
        "bookmarks_enriched_json": str(enriched_json),
        "second_pass_tagging_queue_csv": str(queue_csv),
        "low_confidence_review_csv": str(low_confidence_csv),
        "topic_summary_markdown": str(summary_md),
        "run_metadata_json": str(metadata_json),
    }

    return AnalysisResult(
        output_dir=output_dir,
        input_bookmark_count=input_count,
        analyzed_bookmark_count=len(rows),
        deduplicated=not keep_duplicates,
        with_logseq=logseq_dir is not None,
        files=files,
    )
