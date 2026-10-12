"""In-memory document text extraction for PDF and TXT resumes.

Adheres strictly to FR-1, extracting text in-memory via io.BytesIO and pypdf,
detecting scanned/image-only PDFs, and normalizing whitespace.
"""

import io
import re
from typing import List, Optional, Tuple

import pypdf
from pypdf.errors import PdfReadError

from document_processing.config import DEFAULT_DOC_CONFIG, DocumentProcessingConfig
from document_processing.enums import DocumentType
from document_processing.exceptions import (
    CorruptDocumentError,
    DocumentExtractionError,
    EmptyFileError,
    InsufficientTextError,
    OCRRequiredError,
    TextDecodingError,
)


def normalize_whitespace(text: str) -> str:
    """Normalize raw extracted text whitespace while preserving paragraph and line structure."""
    if not text:
        return ""

    # Strip BOM and leading/trailing whitespace
    text = text.lstrip("\ufeff")

    # 1. Normalize line endings (\r\n and \r -> \n)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")

    # 2. Strip trailing/leading spaces on each line and collapse intra-line horizontal whitespace
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in normalized.split("\n")]

    # 3. Collapse multiple consecutive empty lines into a single blank line separator
    cleaned_lines: List[str] = []
    consecutive_empty = 0
    for line in lines:
        if not line:
            consecutive_empty += 1
            if consecutive_empty <= 1:
                cleaned_lines.append("")
        else:
            consecutive_empty = 0
            cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


class DocumentExtractor:
    """Pure in-memory extractor for PDF and TXT documents.

    Never creates temporary files on disk and maintains zero state between extraction calls.
    """

    def __init__(self, config: Optional[DocumentProcessingConfig] = None) -> None:
        self.config = config or DEFAULT_DOC_CONFIG

    def extract_txt(self, content: bytes) -> Tuple[str, int]:
        """Decode plain text file content using UTF-8 with safe legacy fallbacks.

        Returns:
            Tuple of (extracted_text, page_count=1)

        Raises:
            EmptyFileError: If decoded text has zero characters.
            InsufficientTextError: If text is shorter than minimum resume character count.
            TextDecodingError: If byte stream cannot be decoded by any supported encoding.
        """
        encodings_to_try = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
        decoded_text: Optional[str] = None

        for encoding in encodings_to_try:
            try:
                decoded_text = content.decode(encoding)
                break
            except (UnicodeDecodeError, LookupError):
                continue

        if decoded_text is None:
            raise TextDecodingError(
                "Unable to decode text file. Ensure it is encoded in UTF-8 or compatible text format."
            )

        cleaned_text = normalize_whitespace(decoded_text)

        if not cleaned_text:
            raise EmptyFileError("Text file contains no readable characters.")

        if len(cleaned_text) < self.config.min_resume_char_count:
            raise InsufficientTextError(
                f"Extracted resume text is too short ({len(cleaned_text)} characters; minimum {self.config.min_resume_char_count} required)."
            )

        return cleaned_text, 1

    def extract_pdf(self, content: bytes) -> Tuple[str, int]:
        """Extract text from PDF byte stream in-memory via pypdf.

        Returns:
            Tuple of (extracted_text, page_count)

        Raises:
            CorruptDocumentError: If PDF is malformed, unreadable, or encrypted.
            EmptyFileError: If PDF has zero pages.
            OCRRequiredError: If PDF is scanned or image-only without extractable text.
            InsufficientTextError: If extracted text is below minimum resume character count.
        """
        stream = io.BytesIO(content)

        try:
            reader = pypdf.PdfReader(stream)
        except (PdfReadError, Exception) as exc:
            raise CorruptDocumentError(
                "PDF is corrupt, malformed, or unreadable.", cause=exc
            ) from exc

        if reader.is_encrypted:
            try:
                # Attempt default empty password decryption
                if not reader.decrypt(""):
                    raise CorruptDocumentError("PDF is password-protected or encrypted.")
            except Exception as decrypt_exc:
                raise CorruptDocumentError(
                    "PDF is password-protected or encrypted.", cause=decrypt_exc
                ) from decrypt_exc

        page_count = len(reader.pages)
        if page_count == 0:
            raise EmptyFileError("PDF document contains zero pages.")

        page_texts: List[str] = []
        for page_index, page in enumerate(reader.pages):
            try:
                extracted = page.extract_text()
                if extracted and extracted.strip():
                    page_texts.append(extracted.strip())
            except Exception as page_exc:
                # Page level parsing issue
                continue

        combined_raw = "\n\n".join(page_texts)
        cleaned_text = normalize_whitespace(combined_raw)

        # Scanned PDF detection: Pages exist, but zero text extracted
        if not cleaned_text:
            raise OCRRequiredError(
                "Scanned or image-only PDF detected. OCR is not supported in this POC; please upload a text-based PDF or TXT file."
            )

        # Check for sparse scanned artifact text (< min_resume_char_count)
        if len(cleaned_text) < self.config.min_resume_char_count:
            # Check if alphabetic characters are almost non-existent (typical of scanned artifacts)
            alpha_count = sum(c.isalpha() for c in cleaned_text)
            if alpha_count < 30:
                raise OCRRequiredError(
                    "Scanned or image-only PDF detected (extracted text too sparse). OCR is not supported in this POC; please upload a text-based PDF or TXT file."
                )
            raise InsufficientTextError(
                f"Extracted resume text is too short ({len(cleaned_text)} characters; minimum {self.config.min_resume_char_count} required)."
            )

        return cleaned_text, page_count

    def extract(self, content: bytes, document_type: DocumentType) -> Tuple[str, int]:
        """Extract text from in-memory content based on DocumentType."""
        if document_type == DocumentType.PDF:
            return self.extract_pdf(content)
        elif document_type == DocumentType.TXT:
            return self.extract_txt(content)
        else:
            raise DocumentExtractionError(f"Unsupported document type: {document_type}")
