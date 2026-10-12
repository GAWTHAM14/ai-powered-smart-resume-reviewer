"""Configuration settings and limits for the document-processing layer."""

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class DocumentProcessingConfig:
    """Document processing constraints and limits conforming to FR-1 and FR-2."""

    # Maximum file size: 5 MB (FR-1)
    max_file_size_bytes: int = 5 * 1024 * 1024

    # Minimum meaningful text length for resume content (BR-1.2 and AI-layer contract)
    min_resume_char_count: int = 100

    # Minimum content length for Job Description (BR-2.2 and AI-layer contract)
    min_jd_char_count: int = 50

    # Maximum character length to guard against buffer exhaustion
    max_input_char_count: int = 30000

    # Permitted file extensions (case-insensitive) (BR-1.1)
    allowed_extensions: Tuple[str, ...] = (".pdf", ".txt")


DEFAULT_DOC_CONFIG = DocumentProcessingConfig()
