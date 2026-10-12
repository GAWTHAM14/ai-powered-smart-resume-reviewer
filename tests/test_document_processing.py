"""Comprehensive unit test suite for the Document-Processing Layer.

Verifies in-memory PDF and TXT text extraction, whitespace normalization,
scanned/image-only PDF detection, Job Description validation, and statelessness.
"""

import io
import pytest
import pypdf

from ai.models import ResumeAnalysisRequest
from document_processing.config import DocumentProcessingConfig
from document_processing.enums import DocumentType, ExtractionStatus
from document_processing.exceptions import (
    CorruptDocumentError,
    EmptyFileError,
    FileTooLargeError,
    InsufficientTextError,
    JobDescriptionValidationError,
    OCRRequiredError,
    UnsupportedFileTypeError,
)
from document_processing.extractor import DocumentExtractor, normalize_whitespace
from document_processing.models import DocumentInput, ExtractedDocument
from document_processing.service import DocumentProcessingService
from document_processing.validator import DocumentValidator


def make_test_pdf_bytes(lines: list[str]) -> bytes:
    """Helper to synthesize a fully valid in-memory text-based PDF without ReportLab."""
    stream_content = "BT\n/F1 12 Tf\n"
    y = 750
    for line in lines:
        escaped_line = line.replace("(", "\\(").replace(")", "\\)")
        stream_content += f"72 {y} Td\n({escaped_line}) Tj\n0 -20 Td\n"
        y -= 20
    stream_content += "ET"
    stream_bytes = stream_content.encode("latin1")

    header = b"%PDF-1.4\n"
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin1") + stream_bytes + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    body = b""
    offsets = [0]
    pos = len(header)
    for obj in objs:
        offsets.append(pos)
        body += obj
        pos += len(obj)

    xref_pos = len(header) + len(body)
    xref = b"xref\n0 6\n0000000000 65535 f \n"
    for off in offsets[1:]:
        xref += f"{off:010d} 00000 n \n".encode("latin1")

    trailer = f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin1")
    return header + body + xref + trailer


def make_blank_pdf_bytes(page_count: int = 1) -> bytes:
    """Helper to generate an in-memory PDF with blank pages (simulating scanned/image PDFs)."""
    writer = pypdf.PdfWriter()
    for _ in range(page_count):
        writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


SAMPLE_RESUME_TEXT = (
    "Alex Rivera - Principal Backend Software Engineer\n"
    "Summary: Over 7 years of production engineering building distributed microservices in Python.\n"
    "Technical Skills: Python, FastAPI, Docker, PostgreSQL, Redis, Kubernetes, Apache Kafka, CI/CD.\n"
    "Experience: Designed asynchronous event-driven services handling 15,000 requests per second."
)

SAMPLE_JD_TEXT = (
    "Looking for a Senior Backend Python Developer with 5+ years experience building scalable "
    "microservices using FastAPI and PostgreSQL, containerized with Docker."
)


# --- Extraction Tests ---


def test_extract_valid_utf8_txt():
    """Verify in-memory extraction of valid UTF-8 text resumes."""
    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="alex_rivera.txt",
        content=SAMPLE_RESUME_TEXT.encode("utf-8"),
    )
    result = service.process_document(doc_input)

    assert result.status == ExtractionStatus.EXTRACTED
    assert result.document_type == DocumentType.TXT
    assert "Alex Rivera" in result.text
    assert result.character_count == len(result.text)
    assert result.page_count == 1


def test_extract_txt_with_utf8_bom():
    """Verify text files with UTF-8 BOM are decoded without leading artifacts."""
    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="alex_rivera_bom.txt",
        content=SAMPLE_RESUME_TEXT.encode("utf-8-sig"),
    )
    result = service.process_document(doc_input)

    assert result.status == ExtractionStatus.EXTRACTED
    assert result.text.startswith("Alex Rivera")


def test_extract_txt_with_latin1_encoding():
    """Verify text files with Latin-1 / CP1252 encoding decode safely."""
    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="alex_rivera_latin1.txt",
        content=SAMPLE_RESUME_TEXT.encode("latin-1"),
    )
    result = service.process_document(doc_input)

    assert result.status == ExtractionStatus.EXTRACTED
    assert "Alex Rivera" in result.text


def test_extract_valid_text_pdf():
    """Verify in-memory extraction of text-based PDF resumes."""
    pdf_bytes = make_test_pdf_bytes([
        "Alex Rivera - Principal Backend Software Engineer",
        "Over 7 years of production engineering building distributed microservices in Python.",
        "Technical Skills: Python, FastAPI, Docker, PostgreSQL, Redis, Kubernetes, CI/CD.",
    ])
    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="alex_rivera.pdf",
        content=pdf_bytes,
    )
    result = service.process_document(doc_input)

    assert result.status == ExtractionStatus.EXTRACTED
    assert result.document_type == DocumentType.PDF
    assert "Alex Rivera" in result.text
    assert result.page_count == 1
    assert result.character_count >= 100


def test_extract_multipage_text_pdf():
    """Verify extraction combining pages from a multi-page PDF."""
    pdf_page1 = make_test_pdf_bytes([
        "Alex Rivera - Page 1",
        "Summary of technical background and qualifications in distributed backend systems.",
    ])
    pdf_page2 = make_test_pdf_bytes([
        "Alex Rivera - Page 2",
        "Continued work experience: Senior Engineer at Cloud Systems Inc. Led FastAPI migration.",
    ])

    writer = pypdf.PdfWriter()
    r1 = pypdf.PdfReader(io.BytesIO(pdf_page1))
    r2 = pypdf.PdfReader(io.BytesIO(pdf_page2))
    writer.add_page(r1.pages[0])
    writer.add_page(r2.pages[0])

    buf = io.BytesIO()
    writer.write(buf)
    multipage_bytes = buf.getvalue()

    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="alex_multipage.pdf",
        content=multipage_bytes,
    )
    result = service.process_document(doc_input)

    assert result.status == ExtractionStatus.EXTRACTED
    assert result.page_count == 2
    assert "Page 1" in result.text
    assert "Page 2" in result.text


# --- Edge Cases & Error Handling ---


def test_scanned_image_only_pdf_raises_ocr_required():
    """Verify image-only / scanned PDF with no extractable text raises OCRRequiredError."""
    blank_pdf = make_blank_pdf_bytes(page_count=2)
    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="scanned_resume.pdf",
        content=blank_pdf,
    )

    with pytest.raises(OCRRequiredError) as exc_info:
        service.process_document(doc_input)

    assert "Scanned or image-only PDF detected" in str(exc_info.value)
    assert "OCR is not supported in this POC" in str(exc_info.value)


def test_corrupt_pdf_raises_corrupt_document_error():
    """Verify malformed or corrupted PDF byte stream raises CorruptDocumentError."""
    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="corrupt.pdf",
        content=b"%PDF-1.4 [NOT A VALID PDF STRUCTURE TRUNCATED",
    )

    with pytest.raises(CorruptDocumentError):
        service.process_document(doc_input)


def test_empty_file_zero_bytes_raises_empty_file_error():
    """Verify zero-byte uploaded file raises EmptyFileError."""
    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="empty.pdf",
        content=b"",
    )

    with pytest.raises(EmptyFileError) as exc_info:
        service.process_document(doc_input)
    assert "empty (0 bytes)" in str(exc_info.value)


def test_whitespace_only_txt_raises_empty_file_error():
    """Verify text file with whitespace only raises EmptyFileError."""
    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="blank.txt",
        content=b"   \n\t   \n   ",
    )

    with pytest.raises(EmptyFileError):
        service.process_document(doc_input)


def test_oversized_file_raises_file_too_large_error():
    """Verify file exceeding 5 MB limit raises FileTooLargeError."""
    config = DocumentProcessingConfig(max_file_size_bytes=1024)  # Small limit for test
    service = DocumentProcessingService(config=config)
    doc_input = DocumentInput(
        file_name="huge_resume.txt",
        content=b"A" * 2048,
    )

    with pytest.raises(FileTooLargeError) as exc_info:
        service.process_document(doc_input)
    assert "exceeds maximum allowed size" in str(exc_info.value)


def test_unsupported_extension_raises_unsupported_error():
    """Verify unsupported extensions (.docx, .png, etc.) raise UnsupportedFileTypeError."""
    service = DocumentProcessingService()

    for bad_name in ("resume.docx", "photo.png", "script.exe", "resume"):
        doc_input = DocumentInput(
            file_name=bad_name,
            content=b"Some content bytes",
        )
        with pytest.raises(UnsupportedFileTypeError) as exc_info:
            service.process_document(doc_input)
        assert "Only .pdf and .txt files are supported" in str(exc_info.value)


def test_insufficient_text_length_raises_insufficient_text_error():
    """Verify resume with fewer than 100 characters raises InsufficientTextError."""
    service = DocumentProcessingService()
    doc_input = DocumentInput(
        file_name="short_resume.txt",
        content=b"Alex - Software engineer. Looking for a Python role.",
    )

    with pytest.raises(InsufficientTextError) as exc_info:
        service.process_document(doc_input)
    assert "too short" in str(exc_info.value)


def test_normalize_whitespace_cleans_carriage_returns_and_tabs():
    """Verify whitespace normalization handles Windows newlines and excess blank lines."""
    raw = "Line 1\r\n\r\n   Line 2 \t\t with tabs   \r\n\r\n\r\n\r\nLine 3"
    cleaned = normalize_whitespace(raw)
    assert "Line 1\n\nLine 2 with tabs\n\nLine 3" == cleaned


# --- Job Description Validation Tests ---


def test_validate_job_description_valid():
    """Verify valid Job Description passes validation and normalizes whitespace."""
    validator = DocumentValidator()
    result = validator.validate_job_description(SAMPLE_JD_TEXT, job_title="Senior Python Engineer")

    assert result.character_count >= 50
    assert result.job_title == "Senior Python Engineer"
    assert "FastAPI and PostgreSQL" in result.text


def test_validate_job_description_too_short():
    """Verify Job Description shorter than 50 characters is rejected."""
    validator = DocumentValidator()
    with pytest.raises(JobDescriptionValidationError) as exc_info:
        validator.validate_job_description("Python developer needed.")
    assert "too short" in str(exc_info.value)


def test_validate_job_description_empty():
    """Verify empty Job Description is rejected."""
    validator = DocumentValidator()
    with pytest.raises(JobDescriptionValidationError):
        validator.validate_job_description("    \n\t   ")


# --- Failure Isolation & Statelessness (Refinement 6) ---


def test_processing_service_stateless_and_failure_isolated():
    """Verify service is stateless: a failed processing call does not corrupt subsequent valid calls."""
    service = DocumentProcessingService()

    # 1. First call fails (unsupported extension)
    with pytest.raises(UnsupportedFileTypeError):
        service.process_document(
            DocumentInput(file_name="bad.docx", content=b"dummy bytes")
        )

    # 2. Second call fails (scanned PDF)
    with pytest.raises(OCRRequiredError):
        service.process_document(
            DocumentInput(file_name="scanned.pdf", content=make_blank_pdf_bytes(1))
        )

    # 3. Third call with valid input succeeds completely without interference
    valid_doc = DocumentInput(
        file_name="valid.txt",
        content=SAMPLE_RESUME_TEXT.encode("utf-8"),
    )
    result = service.process_document(valid_doc)

    assert result.status == ExtractionStatus.EXTRACTED
    assert result.file_name == "valid.txt"
    assert "Alex Rivera" in result.text


# --- AI Contract Compatibility Guarantee (Refinement 8) ---


def test_extracted_document_compatible_with_ai_request():
    """Verify ExtractedDocument text and ValidatedJobDescription seamlessly construct ResumeAnalysisRequest."""
    service = DocumentProcessingService()
    validator = DocumentValidator()

    doc_result = service.process_document(
        DocumentInput(file_name="alex_rivera.txt", content=SAMPLE_RESUME_TEXT.encode("utf-8"))
    )
    jd_result = validator.validate_job_description(SAMPLE_JD_TEXT)

    # Seamless contract mapping without transformation issues
    ai_request = ResumeAnalysisRequest(
        analysis_id="an-compat-test",
        job_id="job-101",
        resume_id="res-202",
        file_name=doc_result.file_name,
        job_description=jd_result.text,
        resume_text=doc_result.text,
        technical_question_count=5,
        behavioural_question_count=2,
    )

    assert ai_request.file_name == "alex_rivera.txt"
    assert ai_request.job_description == jd_result.text
    assert ai_request.resume_text == doc_result.text
