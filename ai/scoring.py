"""Deterministic skill normalization, matching, and fit category scoring engine.

Ensures fully reproducible skill overlap calculations while preserving vital technical
identifiers (C, C++, C#, .NET, Node.js) and adhering strictly to configured thresholds.
"""

import math
import re
from typing import List, Optional, Set, Tuple

from ai.config import AISettings, get_ai_settings
from ai.enums import FitCategory
from ai.exceptions import ScoringError


def normalize_skill_name(skill: str) -> str:
    """Normalize a skill identifier for canonical comparison while preserving critical symbols.

    Rules:
    - Strip outer whitespace.
    - Lowercase.
    - Preserve C++, C#, .NET, Node.js, Vue.js, React.js.
    - Normalize hyphens and slashes to spaces where they are token separators.
    - Collapse multiple spaces into a single space.
    """
    if not isinstance(skill, str):
        return ""

    cleaned = skill.strip()
    if not cleaned:
        return ""

    # Check for specific preserved tokens case-insensitively
    lowered = cleaned.lower()

    # 1. Replace '/' and '_' with ' '
    token = re.sub(r"[/_]+", " ", lowered)

    # 2. Replace hyphens with space unless part of word structure
    token = re.sub(r"-+", " ", token)

    # 3. Collapse multiple whitespace
    token = re.sub(r"\s+", " ", token).strip()

    return token


def deduplicate_preserving_order(items: List[str]) -> List[str]:
    """Remove duplicate strings (case-insensitively) while preserving original order and display casing."""
    seen_normalized: Set[str] = set()
    result: List[str] = []

    for item in items:
        if not isinstance(item, str):
            continue
        cleaned = item.strip()
        if not cleaned:
            continue
        norm = normalize_skill_name(cleaned)
        if norm and norm not in seen_normalized:
            seen_normalized.add(norm)
            result.append(cleaned)

    return result


class ScoringEngine:
    """Deterministic scoring engine implementing FR-6.1 and FR-4."""

    def __init__(self, settings: Optional[AISettings] = None) -> None:
        self.settings = settings or get_ai_settings()

    def calculate_match_percentage(
        self,
        required_skills: List[str],
        matching_skills: List[str],
        llm_semantic_percentage: int,
    ) -> Tuple[int, Optional[str]]:
        """Calculate the deterministic skill-match percentage.

        Formula:
            (Number of matched required skills / Total number of required skills) * 100

        Returns:
            Tuple of (calculated_percentage, optional_warning_message)
        """
        # Validate LLM percentage range
        if not (0 <= llm_semantic_percentage <= 100):
            raise ScoringError(
                f"LLM semantic percentage {llm_semantic_percentage} is outside valid range [0, 100]"
            )

        # Normalize and deduplicate required skills
        unique_required = deduplicate_preserving_order(required_skills)
        unique_matching = deduplicate_preserving_order(matching_skills)

        # Build normalized lookup set for matching skills
        normalized_matching_set = {
            normalize_skill_name(s) for s in unique_matching if normalize_skill_name(s)
        }

        total_required = len(unique_required)

        # Fallback rule: If required_skills is empty, fallback to LLM semantic percentage with warning
        if total_required == 0:
            warning = (
                "Empty required skills detected from Job Description. "
                "Calculated percentage fell back to LLM semantic estimate."
            )
            clamped_llm_score = max(0, min(100, int(llm_semantic_percentage)))
            return clamped_llm_score, warning

        # Count matched required skills
        matched_count = 0
        for req in unique_required:
            norm_req = normalize_skill_name(req)
            if norm_req in normalized_matching_set:
                matched_count += 1

        # Prevent division by zero and compute percentage
        raw_percentage = (matched_count / total_required) * 100.0

        # Round to integer and clamp strictly between 0 and 100
        calculated_percentage = int(round(raw_percentage))
        calculated_percentage = max(0, min(100, calculated_percentage))

        return calculated_percentage, None

    def derive_fit_category(self, score_percentage: int) -> FitCategory:
        """Derive fit category from deterministic integer percentage using configured thresholds.

        Thresholds:
            75 - 100: Good Match
            50 - 74:  Average Match
            0 - 49:   Poor Match
        """
        if not (0 <= score_percentage <= 100):
            raise ScoringError(
                f"Score percentage {score_percentage} is outside valid range [0, 100]"
            )

        if score_percentage >= self.settings.good_match_threshold:
            return FitCategory.GOOD_MATCH
        elif score_percentage >= self.settings.average_match_threshold:
            return FitCategory.AVERAGE_MATCH
        else:
            return FitCategory.POOR_MATCH
