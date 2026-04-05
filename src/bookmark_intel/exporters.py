"""Export helpers for analysis artifacts."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def write_topic_summary_markdown(
    path: Path,
    rows: list[dict[str, Any]],
    category_labels: dict[str, str],
    sample_size: int = 8,
) -> None:
    total = len(rows)
    topic_counter = Counter(row.get("primary_topic", "uncategorized") for row in rows)
    topic_examples: dict[str, list[dict[str, Any]]] = defaultdict(list)
    topic_domains: dict[str, Counter[str]] = defaultdict(Counter)

    for row in rows:
        topic = row.get("primary_topic", "uncategorized")
        if len(topic_examples[topic]) < sample_size:
            topic_examples[topic].append(row)
        domain = row.get("domain", "")
        if domain:
            topic_domains[topic][domain] += 1

    lines: list[str] = []
    lines.append("# Bookmark Topic Summary")
    lines.append("")
    lines.append(f"- Total bookmarks analyzed: **{total}**")
    lines.append("")
    lines.append("## Topic Distribution")
    lines.append("")

    for topic_id, count in topic_counter.most_common():
        label = category_labels.get(topic_id, topic_id)
        pct = (count / total * 100) if total else 0
        lines.append(f"- **{label}** (`{topic_id}`): {count} ({pct:.1f}%)")

    lines.append("")
    lines.append("## Topic Samples")
    lines.append("")

    for topic_id, count in topic_counter.most_common():
        label = category_labels.get(topic_id, topic_id)
        lines.append(f"### {label} (`{topic_id}`)")
        lines.append("")
        top_domains = topic_domains[topic_id].most_common(5)
        if top_domains:
            lines.append(
                "- Top domains: "
                + ", ".join(f"`{domain}` ({hits})" for domain, hits in top_domains)
            )
            lines.append("")
        for row in topic_examples[topic_id]:
            title = row.get("title") or "(untitled)"
            url = row.get("url", "")
            confidence = row.get("confidence", "")
            lines.append(f"- [{title}]({url}) - confidence `{confidence}`")
        lines.append("")

    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
