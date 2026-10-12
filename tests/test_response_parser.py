"""Unit tests for response parser and JSON validator (ai/response_parser.py)."""

import json
import pytest

from ai.exceptions import (
    EmptyLLMResponseError,
    InvalidLLMResponseError,
    ResponseValidationError,
)
from ai.response_parser import (
    ResponseParser,
    extract_top_level_json_object,
    strip_markdown_fences,
)

VALID_PAYLOAD = {
    "required_skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "CI/CD"],
    "matching_skills": ["Python", "FastAPI", "Docker"],
    "missing_skills": ["PostgreSQL", "CI/CD"],
    "strengths": ["Solid FastAPI experience"],
    "improvement_areas": ["Needs relational DB experience"],
    "llm_skill_match_percentage": 60,
    "justification": "Candidate meets 3 of 5 core competencies.",
    "technical_questions": [
        "1. How do you structure dependency injection in FastAPI?",
        "2. What is your approach to multi-stage Docker builds?",
        "3. How do you implement automated unit testing in Python?",
        "4. What async patterns do you use to prevent blocking event loops?",
        "5. How do you monitor API response times?",
    ],
    "behavioural_questions": [
        "1. Tell me about a time you handled conflicting project priorities.",
        "2. How do you share knowledge and mentor junior engineers?",
    ],
    "warnings": [],
}


def test_parse_valid_json_string():
    """Verify parsing of clean, raw JSON output."""
    parser = ResponseParser()
    raw = json.dumps(VALID_PAYLOAD)
    result = parser.parse_raw_response(raw)

    assert result.llm_skill_match_percentage == 60
    assert len(result.technical_questions) == 5
    assert len(result.behavioural_questions) == 2
    assert result.technical_questions[0] == "How do you structure dependency injection in FastAPI?"


def test_parse_json_wrapped_in_markdown_fences():
    """Verify parsing when output contains ```json ... ``` code fences."""
    parser = ResponseParser()
    raw = f"```json\n{json.dumps(VALID_PAYLOAD, indent=2)}\n```"
    result = parser.parse_raw_response(raw)
    assert result.llm_skill_match_percentage == 60


def test_parse_with_leading_and_trailing_conversational_text():
    """Verify fallback parser extracts JSON object when surrounded by chat conversational text."""
    parser = ResponseParser()
    raw = (
        "Here is the evaluation you requested:\n\n"
        f"{json.dumps(VALID_PAYLOAD)}\n\n"
        "Let me know if you need any adjustments!"
    )
    result = parser.parse_raw_response(raw)
    assert result.llm_skill_match_percentage == 60


def test_parse_empty_or_whitespace_raises_empty_error():
    """Verify empty response raises EmptyLLMResponseError."""
    parser = ResponseParser()
    with pytest.raises(EmptyLLMResponseError):
        parser.parse_raw_response("   ")


def test_parse_malformed_json_raises_invalid_error():
    """Verify unparseable syntax raises InvalidLLMResponseError."""
    parser = ResponseParser()
    with pytest.raises(InvalidLLMResponseError):
        parser.parse_raw_response("{'broken': json, invalid")


def test_parse_no_json_object_raises_invalid_error():
    """Verify plain text without JSON raises InvalidLLMResponseError."""
    parser = ResponseParser()
    with pytest.raises(InvalidLLMResponseError):
        parser.parse_raw_response("I am unable to review this candidate because of reason X.")


def test_missing_required_field_raises_validation_error():
    """Verify missing required fields (e.g. justification) raises ResponseValidationError."""
    incomplete = dict(VALID_PAYLOAD)
    del incomplete["justification"]
    parser = ResponseParser()

    with pytest.raises(ResponseValidationError):
        parser.parse_raw_response(json.dumps(incomplete))


def test_invalid_percentage_raises_validation_error():
    """Verify percentage outside 0-100 raises ResponseValidationError."""
    invalid_score = dict(VALID_PAYLOAD)
    invalid_score["llm_skill_match_percentage"] = 120
    parser = ResponseParser()

    with pytest.raises(ResponseValidationError):
        parser.parse_raw_response(json.dumps(invalid_score))


def test_incorrect_question_counts_raise_validation_error():
    """Verify non-exact technical or behavioural question counts raise ResponseValidationError."""
    parser = ResponseParser()

    fewer_tech = dict(VALID_PAYLOAD)
    fewer_tech["technical_questions"] = VALID_PAYLOAD["technical_questions"][:4]
    with pytest.raises(ResponseValidationError) as exc_info:
        parser.parse_raw_response(json.dumps(fewer_tech), expected_technical_count=5)
    assert "Expected exactly 5 technical questions" in str(exc_info.value)

    fewer_behav = dict(VALID_PAYLOAD)
    fewer_behav["behavioural_questions"] = VALID_PAYLOAD["behavioural_questions"][:1]
    with pytest.raises(ResponseValidationError) as exc_info:
        parser.parse_raw_response(json.dumps(fewer_behav), expected_behavioural_count=2)
    assert "Expected exactly 2 behavioural questions" in str(exc_info.value)


def test_question_with_protected_attributes_rejected():
    """Verify questions inquiring about age, marital status, or religion are rejected."""
    parser = ResponseParser()
    discriminatory = dict(VALID_PAYLOAD)
    discriminatory["behavioural_questions"] = [
        "What is your marital status and how does it affect your availability?",
        "Tell me about a time you handled conflict.",
    ]
    with pytest.raises(ResponseValidationError) as exc_info:
        parser.parse_raw_response(json.dumps(discriminatory))
    assert "violates non-discrimination policy" in str(exc_info.value)
