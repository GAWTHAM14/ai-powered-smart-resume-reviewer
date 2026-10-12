"""Manual Terminal Verification for the Document-Processing Layer.

Demonstrates in-memory text extraction for synthetic TXT and PDF documents,
confirming full integration readiness with the downstream AI-analysis layer.
"""

from pathlib import Path
import sys

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.models import ResumeAnalysisRequest
from document_processing.models import DocumentInput
from document_processing.service import DocumentProcessingService
from document_processing.validator import DocumentValidator
from tests.test_document_processing import make_test_pdf_bytes

SYNTHETIC_TXT_CONTENT = """Alex Rivera
Principal Backend Engineer | alex.rivera@example.com

PROFESSIONAL SUMMARY
Senior Software Engineer with 7+ years of experience designing and operating
resilient distributed microservices, low-latency asynchronous APIs, and real-time
event pipelines.

CORE COMPETENCIES
- Languages & Frameworks: Python, FastAPI, Starlette, SQL
- Data & Storage: PostgreSQL, Redis, Apache Kafka
- Infrastructure: Docker, Kubernetes, CI/CD, Terraform

EXPERIENCE
Lead Backend Engineer - CloudScale Technologies (2021 - Present)
- Architected and delivered 12+ FastAPI backend microservices handling 25,000 requests/sec.
- Designed PostgreSQL partitioning schemes reducing query execution time by 60%.
- Containerized applications using multi-stage Docker builds.
"""

SYNTHETIC_PDF_LINES = [
    "Jordan Lee - Senior Cloud Data Engineer",
    "Email: jordan.lee@example.com | Phone: 555-0199",
    "SUMMARY:",
    "Data Platform Engineer with 5+ years building scalable ETL pipelines in Python and SQL.",
    "TECHNICAL COMPETENCIES:",
    "Python, SQL, AWS (S3, RDS, EC2), Apache Kafka, Git, Linux, Docker.",
    "EXPERIENCE:",
    "Cloud Data Platform Engineer - Nexus Data Solutions (2020 - Present)",
    "Developed automated data pipelines handling 5TB daily log records with Apache Kafka and AWS S3.",
    "Optimized relational SQL database schemas on AWS RDS reducing query timeouts to zero.",
]

SYNTHETIC_JD = """We are seeking a Senior Backend Python Developer with 5+ years of experience
building production-grade microservices with FastAPI and PostgreSQL, containerized with Docker,
and deployed through automated CI/CD pipelines.
"""


def run_manual_document_tests() -> int:
    service = DocumentProcessingService()
    validator = DocumentValidator()

    print("\n" + "=" * 70)
    print(" DOCUMENT PROCESSING LAYER - MANUAL TERMINAL VERIFICATION")
    print("=" * 70)

    # 1. Synthetic TXT Extraction Test
    print("\n[*] TEST 1: Synthetic TXT Document Extraction")
    txt_bytes = SYNTHETIC_TXT_CONTENT.encode("utf-8")
    txt_input = DocumentInput(
        file_name="alex_rivera_resume.txt",
        content=txt_bytes,
        content_type="text/plain",
        reported_file_size=len(txt_bytes),
    )

    try:
        txt_result = service.process_document(txt_input)
        print(f"    Status         : {txt_result.status}")
        print(f"    File Name      : {txt_result.file_name}")
        print(f"    Document Type  : {txt_result.document_type}")
        print(f"    Character Count: {txt_result.character_count}")
        print(f"    Page Count     : {txt_result.page_count}")
        print("    Preview (first 150 chars):")
        print(f"    \"{txt_result.text[:150]}...\"")
        print("    [PASS] TXT extraction verified successfully.")
    except Exception as exc:
        print(f"    [FAIL] TXT extraction error: {exc}")
        return 1

    # 2. Synthetic PDF Extraction Test
    print("\n[*] TEST 2: Synthetic Text-Based PDF Document Extraction")
    pdf_bytes = make_test_pdf_bytes(SYNTHETIC_PDF_LINES)
    pdf_input = DocumentInput(
        file_name="jordan_lee_resume.pdf",
        content=pdf_bytes,
        content_type="application/pdf",
        reported_file_size=len(pdf_bytes),
    )

    try:
        pdf_result = service.process_document(pdf_input)
        print(f"    Status         : {pdf_result.status}")
        print(f"    File Name      : {pdf_result.file_name}")
        print(f"    Document Type  : {pdf_result.document_type}")
        print(f"    Character Count: {pdf_result.character_count}")
        print(f"    Page Count     : {pdf_result.page_count}")
        print("    Preview (first 150 chars):")
        print(f"    \"{pdf_result.text[:150]}...\"")
        print("    [PASS] PDF extraction verified successfully.")
    except Exception as exc:
        print(f"    [FAIL] PDF extraction error: {exc}")
        return 1

    # 3. Downstream AI Contract Compatibility Demonstration
    print("\n[*] TEST 3: Downstream AI Contract Mapping Verification")
    try:
        val_jd = validator.validate_job_description(SYNTHETIC_JD)
        ai_req = ResumeAnalysisRequest(
            analysis_id="an-manual-doc-01",
            job_id="job-manual-1",
            resume_id="res-manual-1",
            file_name=pdf_result.file_name,
            job_description=val_jd.text,
            resume_text=pdf_result.text,
            technical_question_count=5,
            behavioural_question_count=2,
        )
        print("    [PASS] ResumeAnalysisRequest created successfully with extracted text.")
        print(f"    Analysis ID       : {ai_req.analysis_id}")
        print(f"    JD Char Count     : {len(ai_req.job_description)}")
        print(f"    Resume Char Count : {len(ai_req.resume_text)}")
    except Exception as exc:
        print(f"    [FAIL] Contract mapping error: {exc}")
        return 1

    print("\n" + "=" * 70)
    print(" ALL DOCUMENT PROCESSING MANUAL TESTS PASSED")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(run_manual_document_tests())
