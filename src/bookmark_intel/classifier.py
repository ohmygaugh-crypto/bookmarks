"""Topic classification logic for bookmarks."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from .bookmarks import BookmarkRecord
from .taxonomy import CategorySpec, Taxonomy


@dataclass(slots=True)
class ClassificationResult:
    """Classification payload for one bookmark."""

    primary_topic: str
    secondary_topics: list[str]
    confidence: float
    scores: dict[str, float]
    matched_terms: dict[str, list[str]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "primary_topic": self.primary_topic,
            "secondary_topics": self.secondary_topics,
            "confidence": self.confidence,
            "scores": self.scores,
            "matched_terms": self.matched_terms,
        }


class TopicClassifier:
    """Deterministic weighted classifier driven by taxonomy keywords."""

    def __init__(self, taxonomy: Taxonomy) -> None:
        self.taxonomy = taxonomy
        self._category_map = taxonomy.category_map()

    @staticmethod
    def _domain_match(domain: str, category: CategorySpec) -> bool:
        if not domain or not category.domains:
            return False
        for known in category.domains:
            if domain == known or domain.endswith(f".{known}"):
                return True
        return False

    def classify(
        self,
        bookmark: BookmarkRecord,
        note_topic_hints: dict[str, float] | None = None,
    ) -> ClassificationResult:
        note_topic_hints = note_topic_hints or {}

        score_map: dict[str, float] = {}
        matched: dict[str, set[str]] = defaultdict(set)
        joined_phrase_space = " ".join(
            [
                bookmark.title.lower(),
                bookmark.folder_path.lower(),
                bookmark.url.lower(),
            ]
        )

        for category in self.taxonomy.categories:
            if category.id == self.taxonomy.uncategorized_id:
                continue

            score = 0.0

            for token in bookmark.title_tokens:
                if token in category.keyword_tokens:
                    score += 3.0
                    matched[category.id].add(token)

            for token in bookmark.folder_tokens:
                if token in category.keyword_tokens:
                    score += 1.6
                    matched[category.id].add(token)

            for token in bookmark.url_tokens:
                if token in category.url_tokens:
                    score += 2.0
                    matched[category.id].add(token)
                elif token in category.keyword_tokens:
                    score += 1.2
                    matched[category.id].add(token)

            if self._domain_match(bookmark.domain, category):
                score += 4.0
                matched[category.id].add(f"domain:{bookmark.domain}")

            for phrase in category.phrase_keywords:
                if phrase and phrase in joined_phrase_space:
                    score += 2.5
                    matched[category.id].add(f"phrase:{phrase}")

            hint = float(note_topic_hints.get(category.id, 0.0))
            if hint > 0:
                score += hint * self.taxonomy.logseq_boost_multiplier
                matched[category.id].add("logseq_context")

            if score > 0:
                score_map[category.id] = round(score, 3)

        if not score_map:
            return ClassificationResult(
                primary_topic=self.taxonomy.uncategorized_id,
                secondary_topics=[],
                confidence=0.0,
                scores={},
                matched_terms={},
            )

        ranked = sorted(score_map.items(), key=lambda x: x[1], reverse=True)
        top_id, top_score = ranked[0]
        if top_score < self.taxonomy.min_score:
            return ClassificationResult(
                primary_topic=self.taxonomy.uncategorized_id,
                secondary_topics=[],
                confidence=0.0,
                scores=score_map,
                matched_terms={
                    cat: sorted(terms) for cat, terms in matched.items() if terms
                },
            )

        secondary_topics: list[str] = []
        for cat_id, cat_score in ranked[1:]:
            if len(secondary_topics) >= self.taxonomy.max_secondary:
                break
            if top_score <= 0:
                continue
            if (cat_score / top_score) >= self.taxonomy.secondary_ratio:
                secondary_topics.append(cat_id)

        runner_up = ranked[1][1] if len(ranked) > 1 else 0.0
        confidence = round(top_score / (top_score + runner_up + 1.0), 3)

        return ClassificationResult(
            primary_topic=top_id,
            secondary_topics=secondary_topics,
            confidence=confidence,
            scores=score_map,
            matched_terms={cat: sorted(terms) for cat, terms in matched.items() if terms},
        )

    def topic_label(self, topic_id: str) -> str:
        category = self._category_map.get(topic_id)
        return category.label if category else topic_id
