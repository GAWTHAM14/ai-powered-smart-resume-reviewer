"""Structured LLM response parsing, markdown fence removal, and schema validation.

Guarantees that raw LLM output is parsed robustly, conforms to the expected contract,
meets exact question counts, and contains zero fabricated or malformed sections.
"""

import json
import re
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from ai.exceptions import (
    EmptyLLMResponseError,
    InvalidLLMResponseError,
    ResponseValidationError,
)
from ai.models import LLMRawAnalysisResponse
from ai.scoring import deduplicate_preserving_order

# Sensitive attribute keywords forbidden in interview questions
FORBIDDEN_QUESTION_TERMS = [
    "age",
    "how old",
    "gender",
    "sex",
    "religion",
    "religious",
    "marital status",
    "married",
    "spouse",
    "children",
    "pregnant",
    "pregnancy",
    "disability",
    "handicap",
    "health condition",
    "medical history",
    "nationality",
    "race",
    "caste",
    "ethnicity",
    "residential address",
    "home address",
    "sexual orientation",
]


def strip_markdown_fences(raw_text: str) -> str:
    """Strip optional ```json ... ``` or ``` ... ``` markdown fences and whitespace."""
    text = raw_text.strip()
    fence_pattern = r"^```(?:json)?\s*\n?(.*?)\n?```$"
    match = re.search(fence_pattern, text, flags=re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return text


def extract_top_level_json_object(text: str) -> Optional[str]:
    """Extract the first complete top-level JSON object from text using brace tracking."""
    start_idx = text.find("{")
    if start_idx == -1:
        return None

    depth = 0
    in_string = False
    escape = False

    for i in range(start_idx, len(text)):
        char = text[i]

        if escape:
            escape = False
            continue

        if char == "\\":
            if in_string:
                escape = True
            continue

        if char == '"':
            in_string = not in_string
            continue

        if not in_string:
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return text[start_idx : i + 1]

    return None


def clean_question_list(questions: List[str]) -> List[str]:
    """Clean questions by removing blanks, leading numbers/bullets, and duplicates."""
    cleaned: List[str] = []
    seen: set[str] = set()

    for q in questions:
        if not isinstance(q, str):
            continue
        stripped = re.sub(r"^[\d\.\-\)\*\s]+", "", q).strip()
        if not stripped:
            continue
        key = stripped.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(stripped)

    return cleaned


def validate_questions_against_protected_attributes(questions: List[str]) -> None:
    """Validate that interview questions do not inquire about protected or sensitive attributes."""
    for q in questions:
        q_lower = q.lower()
        for term in FORBIDDEN_QUESTION_TERMS:
            pattern = rf"\b{re.escape(term)}\b"
            if re.search(pattern, q_lower):
                raise ResponseValidationError(
                    f"Generated interview question violates non-discrimination policy: inquires about '{term}'"
                )


class ResponseParser:
    """Parser and validator for LLM structured responses."""

    def parse_raw_response(
        self,
        raw_content: str,
        expected_technical_count: int = 5,
        expected_behavioural_count: int = 2,
    ) -> LLMRawAnalysisResponse:
        """Parse raw LLM response text into validated LLMRawAnalysisResponse.

        Raises:
            EmptyLLMResponseError: When response is empty.
            InvalidLLMResponseError: When text cannot be parsed as JSON.
            ResponseValidationError: When structure violates domain constraints or schema.
        """
        if not raw_content or not raw_content.strip():
            raise EmptyLLMResponseError("LLM returned an empty or whitespace-only response")

        stripped_content = strip_markdown_fences(raw_content)

        # 1. Attempt standard JSON parsing
        parsed_dict: Optional[Dict[str, Any]] = None
        try:
            parsed_dict = json.loads(stripped_content)
        except json.JSONDecodeError:
            # 2. Attempt extracting first complete top-level JSON object
            extracted = extract_top_level_json_object(stripped_content)
            if extracted:
                try:
                    parsed_dict = json.loads(extracted)
                except json.JSONDecodeError as err:
                    raise InvalidLLMResponseError(
                        "Extracted JSON block is malformed and could not be decoded",
                        cause=err,
                    ) from err
            else:
                raise InvalidLLMResponseError(
                    "Model response does not contain a valid JSON object"
                )

        if not isinstance(parsed_dict, dict):
            raise InvalidLLMResponseError("Model response did not produce a JSON object (dictionary)")

        # 3. Validate against Pydantic schema
        try:
            raw_model = LLMRawAnalysisResponse.model_validate(parsed_dict)
        except ValidationError as val_err:
            raise ResponseValidationError(
                f"LLM response failed schema validation: {val_err.errors()}",
                cause=val_err,
            ) from val_err

        # 4. Clean and deduplicate lists
        raw_model.required_skills = deduplicate_preserving_order(raw_model.required_skills)
        raw_model.matching_skills = deduplicate_preserving_order(raw_model.matching_skills)
        raw_model.missing_skills = deduplicate_preserving_order(raw_model.missing_skills)
        raw_model.strengths = [s.strip() for s in raw_model.strengths if s.strip()]
        raw_model.improvement_areas = [
            i.strip() for i in raw_model.improvement_areas if i.strip()
        ]

        cleaned_tech_questions = clean_question_list(raw_model.technical_questions)
        cleaned_behav_questions = clean_question_list(raw_model.behavioural_questions)

        # 5. Question count validation (must exactly match expected counts)
        if len(cleaned_tech_questions) != expected_technical_count:
            raise ResponseValidationError(
                f"Expected exactly {expected_technical_count} technical questions, but received {len(cleaned_tech_questions)}"
            )

        if len(cleaned_behav_questions) != expected_behavioural_count:
            raise ResponseValidationError(
                f"Expected exactly {expected_behavioural_count} behavioural questions, but received {len(cleaned_behav_questions)}"
            )

        # 6. Ethical validation of questions
        validate_questions_against_protected_attributes(cleaned_tech_questions)
        validate_questions_against_protected_attributes(cleaned_behav_questions)

        raw_model.technical_questions = cleaned_tech_questions
        raw_model.behavioural_questions = cleaned_behav_questions

        return raw_model
