"""Unit tests for deterministic scoring and skill normalization (ai/scoring.py)."""

import pytest

from ai.enums import FitCategory
from ai.exceptions import ScoringError
from ai.scoring import (
    ScoringEngine,
    deduplicate_preserving_order,
    normalize_skill_name,
)


def test_normalize_skill_name_preserves_special_technical_symbols():
    """Verify C++, C#, .NET, and Node.js are preserved through normalization."""
    assert normalize_skill_name("C++") == "c++"
    assert normalize_skill_name("c#") == "c#"
    assert normalize_skill_name(".NET") == ".net"
    assert normalize_skill_name("Node.js") == "node.js"
    assert normalize_skill_name("  Vue.JS  ") == "vue.js"
    assert normalize_skill_name("React.JS") == "react.js"
    assert normalize_skill_name("C") == "c"


def test_normalize_skill_name_handles_hyphens_and_slashes():
    """Verify separators like hyphens and slashes are cleanly converted to spaces."""
    assert normalize_skill_name("front-end") == "front end"
    assert normalize_skill_name("CI/CD") == "ci cd"
    assert normalize_skill_name("REST_API") == "rest api"
    assert normalize_skill_name("  machine   learning  ") == "machine learning"


def test_deduplicate_preserving_order():
    """Verify duplicates are filtered case-insensitively while preserving first casing and order."""
    skills = ["Python", "python", "FASTAPI", "FastAPI", "Docker", "docker "]
    result = deduplicate_preserving_order(skills)
    assert result == ["Python", "FASTAPI", "Docker"]


def test_calculate_match_percentage_all_matched():
    """Verify 100% when all required skills are matched."""
    engine = ScoringEngine()
    req = ["Python", "FastAPI", "Docker"]
    matching = ["docker", "PYTHON", "fastapi"]

    score, warning = engine.calculate_match_percentage(req, matching, llm_semantic_percentage=95)
    assert score == 100
    assert warning is None
    assert engine.derive_fit_category(score) == FitCategory.GOOD_MATCH


def test_calculate_match_percentage_none_matched():
    """Verify 0% when zero required skills are matched."""
    engine = ScoringEngine()
    req = ["Python", "FastAPI", "Docker"]
    matching = ["Java", "Rust", "Go"]

    score, warning = engine.calculate_match_percentage(req, matching, llm_semantic_percentage=10)
    assert score == 0
    assert warning is None
    assert engine.derive_fit_category(score) == FitCategory.POOR_MATCH


def test_calculate_match_percentage_good_average_poor():
    """Verify category thresholds for Good (>=75), Average (50-74), and Poor (<50)."""
    engine = ScoringEngine()

    req = ["Skill1", "Skill2", "Skill3", "Skill4", "Skill5"]
    match_good = ["Skill1", "Skill2", "Skill3", "Skill4"]
    score_good, _ = engine.calculate_match_percentage(req, match_good, 80)
    assert score_good == 80
    assert engine.derive_fit_category(score_good) == FitCategory.GOOD_MATCH

    match_avg = ["Skill1", "Skill2", "Skill3"]
    score_avg, _ = engine.calculate_match_percentage(req, match_avg, 60)
    assert score_avg == 60
    assert engine.derive_fit_category(score_avg) == FitCategory.AVERAGE_MATCH

    match_poor = ["Skill1"]
    score_poor, _ = engine.calculate_match_percentage(req, match_poor, 20)
    assert score_poor == 20
    assert engine.derive_fit_category(score_poor) == FitCategory.POOR_MATCH


def test_duplicate_skills_counted_once():
    """Verify duplicates in required or matching lists do not skew the percentage."""
    engine = ScoringEngine()
    req = ["Python", "python", "Python", "FastAPI"]
    matching = ["Python", "PYTHON", "python"]

    score, _ = engine.calculate_match_percentage(req, matching, 50)
    assert score == 50
    assert engine.derive_fit_category(score) == FitCategory.AVERAGE_MATCH


def test_special_symbols_in_scoring():
    """Verify C++, C#, .NET, and Node.js match accurately in scoring engine."""
    engine = ScoringEngine()
    req = ["C++", "C#", ".NET", "Node.js"]
    matching = ["c++", "c#", ".net", "node.js"]

    score, _ = engine.calculate_match_percentage(req, matching, 90)
    assert score == 100


def test_empty_required_skills_fallback():
    """Verify fallback to validated LLM percentage when required_skills is empty, with warning."""
    engine = ScoringEngine()
    req = []
    matching = ["Python"]

    score, warning = engine.calculate_match_percentage(req, matching, llm_semantic_percentage=68)
    assert score == 68
    assert warning is not None
    assert "fell back to LLM semantic estimate" in warning
    assert engine.derive_fit_category(score) == FitCategory.AVERAGE_MATCH


def test_invalid_percentage_bounds_raise_scoring_error():
    """Verify out-of-bounds percentages raise ScoringError."""
    engine = ScoringEngine()
    with pytest.raises(ScoringError):
        engine.calculate_match_percentage(["Python"], ["Python"], llm_semantic_percentage=105)

    with pytest.raises(ScoringError):
        engine.derive_fit_category(-5)
