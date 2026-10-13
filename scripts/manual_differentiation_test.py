"""Manual verification script for runtime AI differentiation with Job A and Job B."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai.analysis_service import ResumeAnalysisService
from database.connection import create_database_engine, session_scope
from database.enums import JobStatus
from database.initialization import init_db
from database.repositories.analysis_repository import AnalysisRepository
from document_processing.models import DocumentInput
from document_processing.service import DocumentProcessingService
from presentation.data_loader import load_presentation_data
from services.batch_analysis_service import BatchAnalysisService
from services.job_service import JobService
from services.models import BatchAnalysisRequest


# Job Descriptions
JD_PYTHON = """
Position: Senior Python Developer
Location: Remote
Requirements:
- 5+ years of extensive backend development with Python, FastAPI, and Flask
- Deep experience in PostgreSQL schema design, indexing, and SQLAlchemy ORM
- Containerization with Docker and deployment via Docker Compose
- Solid understanding of asynchronous programming, asyncio, and RESTful APIs
"""

JD_JAVA = """
Position: Senior Java Enterprise Engineer
Location: Remote
Requirements:
- 5+ years building enterprise microservices with Java, Spring Boot, and Hibernate
- Experience with Apache Kafka message brokers, distributed streaming, and event-driven architecture
- Experience with Kubernetes orchestration, Helm charts, and container deployments
- Strong relational database experience with Oracle or PostgreSQL
"""

# Resumes for Job A (Python)
RESUME_PYTHON_GOOD = """
Alex Chen - Lead Python Engineer
Over 7 years of specialized backend engineering experience.
Core Skills: Python, FastAPI, PostgreSQL, Docker, AsyncIO, Redis, SQLAlchemy.
Experience:
- Architected high-throughput asynchronous REST microservices using FastAPI and Python 3.11.
- Optimized PostgreSQL database queries, reducing p99 response times from 350ms to 28ms.
- Containerized 12 enterprise microservices with multi-stage Docker builds.
"""

RESUME_PYTHON_AVG = """
Jordan Taylor - Backend Developer
3 years of software development experience with Python, Django, and MySQL.
Core Skills: Python, Django, MySQL, Git, REST APIs.
Experience:
- Built internal web applications using Python and Django MVC framework.
- Maintained relational database tables in MySQL and wrote basic REST endpoints.
- Basic exposure to Docker and container concepts, but primary experience is on VMs.
"""

RESUME_PYTHON_POOR = """
Morgan Reed - Frontend UI Specialist
4 years of frontend development experience building user interfaces.
Core Skills: JavaScript, React, HTML5, CSS3, Redux, Figma.
Experience:
- Developed responsive web applications using React and TypeScript.
- Designed UI design systems and integrated third-party REST APIs.
- No direct backend Python or server-side database engineering experience.
"""

# Resumes for Job B (Java)
RESUME_JAVA_FOCUSED = """
Devin Patel - Senior Java Architect
8 years of enterprise application design in Java and Spring ecosystem.
Core Skills: Java, Spring Boot, Apache Kafka, Kubernetes, Hibernate, PostgreSQL.
Experience:
- Designed event-driven financial processing engines using Spring Boot and Apache Kafka.
- Deployed and scaled Java microservices across multi-region Kubernetes clusters.
- Extensive Hibernate ORM optimization and PostgreSQL relational modeling.
"""

RESUME_JAVA_PYTHON_MISMATCH = """
Samir Khan - Python Scripting Developer
4 years of automation and backend scripting with Python and Bash.
Core Skills: Python, Bash, AWS S3, Linux, Git.
Experience:
- Automated ETL pipeline ingestion scripts using Python and AWS Lambda.
- Wrote data wrangling scripts with Pandas and shell utilities.
- No production enterprise Java or Spring Boot development experience.
"""


def run_differentiation_verification():
    print("=" * 80)
    print("RUNTIME AI DIFFERENTIATION VERIFICATION (Job A vs Job B)")
    print("=" * 80)

    engine = create_database_engine("sqlite:///:memory:")
    init_db(engine)

    job_service = JobService(session_factory=engine)
    doc_service = DocumentProcessingService()
    ai_service = ResumeAnalysisService()  # Uses live provider resolved from AISettings (.env)
    batch_service = BatchAnalysisService(
        doc_service=doc_service,
        ai_service=ai_service,
        session_factory=engine,
    )

    print(f"\n[1] Runtime Provider Identified: {ai_service.provider.provider_name} (Model: {ai_service.provider.model_name})")

    # -----------------------------------------------------------------------
    # JOB A: Senior Python Developer
    # -----------------------------------------------------------------------
    print("\n[2] Creating Job A: Senior Python Developer...")
    job_a = job_service.create_job(job_description=JD_PYTHON, job_title="Senior Python Developer")
    print(f"    Job A Created: ID #{job_a.job_id} [{job_a.status}]")

    files_a = [
        DocumentInput(file_name="alex_chen_good_python.txt", content=RESUME_PYTHON_GOOD.encode("utf-8")),
        DocumentInput(file_name="jordan_taylor_avg_python.txt", content=RESUME_PYTHON_AVG.encode("utf-8")),
        DocumentInput(file_name="morgan_reed_poor_python.txt", content=RESUME_PYTHON_POOR.encode("utf-8")),
    ]

    print("    Running Batch Analysis for Job A (3 candidates)...")
    result_a = batch_service.process_batch(BatchAnalysisRequest(job_id=job_a.job_id, files=files_a))
    assert result_a.final_job_status == JobStatus.COMPLETED
    assert result_a.successful_count == 3
    print(f"    Job A Batch Complete: {result_a.successful_count} evaluated.")

    # -----------------------------------------------------------------------
    # JOB B: Senior Java Developer
    # -----------------------------------------------------------------------
    print("\n[3] Creating Job B: Senior Java Enterprise Engineer...")
    job_b = job_service.create_job(job_description=JD_JAVA, job_title="Senior Java Enterprise Engineer")
    assert job_b.job_id != job_a.job_id
    print(f"    Job B Created: ID #{job_b.job_id} [{job_b.status}]")

    files_b = [
        DocumentInput(file_name="devin_patel_java_focused.txt", content=RESUME_JAVA_FOCUSED.encode("utf-8")),
        DocumentInput(file_name="samir_khan_python_mismatch.txt", content=RESUME_JAVA_PYTHON_MISMATCH.encode("utf-8")),
    ]

    print("    Running Batch Analysis for Job B (2 candidates)...")
    result_b = batch_service.process_batch(BatchAnalysisRequest(job_id=job_b.job_id, files=files_b))
    assert result_b.final_job_status == JobStatus.COMPLETED
    assert result_b.successful_count == 2
    print(f"    Job B Batch Complete: {result_b.successful_count} evaluated.")

    # -----------------------------------------------------------------------
    # COMPARISON & VERIFICATION OF PERSISTED RESULTS
    # -----------------------------------------------------------------------
    print("\n[4] Inspecting Persisted Evaluations from SQLite...")

    data_a = load_presentation_data(job_a.job_id, engine, job_service)
    data_b = load_presentation_data(job_b.job_id, engine, job_service)

    assert data_a is not None and len(data_a.analyses) == 3
    assert data_b is not None and len(data_b.analyses) == 2

    # Verification 3: Unique analysis IDs across all candidates
    all_analysis_ids = [a["analysis_id"] for a in data_a.analyses] + [b["analysis_id"] for b in data_b.analyses]
    assert len(set(all_analysis_ids)) == 5
    print("    [PASS] All 5 candidates received distinct, unique analysis IDs.")

    # Verification 4 & 5: Required skills differ between Python JD and Java JD
    req_skills_a = set(data_a.analyses[0]["required_skills"])
    req_skills_b = set(data_b.analyses[0]["required_skills"])
    print(f"    Job A Required Skills: {sorted(list(req_skills_a))}")
    print(f"    Job B Required Skills: {sorted(list(req_skills_b))}")
    assert req_skills_a != req_skills_b, "Python JD and Java JD must not have identical required skills!"
    print("    [PASS] Required-skill lists genuinely vary between Python and Java jobs.")

    # Verification 6: Candidate skill matches differ according to resume evidence
    print("\n[5] Job A Candidate Breakdown:")
    for c in data_a.analyses:
        print(f"    - {c['file_name']}: Score={c['skill_match_percentage']}% | Fit={c['fit_category']}")
        print(f"      Matched: {c['matching_skills']}")
        print(f"      Missing: {c['missing_skills']}")
        print(f"      Justification: {c['justification'][:90]}...")

    print("\n[6] Job B Candidate Breakdown:")
    for c in data_b.analyses:
        print(f"    - {c['file_name']}: Score={c['skill_match_percentage']}% | Fit={c['fit_category']}")
        print(f"      Matched: {c['matching_skills']}")
        print(f"      Missing: {c['missing_skills']}")
        print(f"      Justification: {c['justification'][:90]}...")

    # Assert scores differ within Job A
    scores_a = [c["skill_match_percentage"] for c in data_a.analyses]
    assert len(set(scores_a)) > 1, f"Job A scores must not be identical across candidates! Got: {scores_a}"
    print(f"\n    [PASS] Candidate scores in Job A genuinely vary: {scores_a}")

    # Assert scores differ in Job B
    scores_b = [c["skill_match_percentage"] for c in data_b.analyses]
    assert len(set(scores_b)) > 1, f"Job B scores must not be identical across candidates! Got: {scores_b}"
    print(f"    [PASS] Candidate scores in Job B genuinely vary: {scores_b}")

    # Verification 7, 8, 9: Isolation per job
    job_a_resumes = {c["file_name"] for c in data_a.analyses}
    job_b_resumes = {c["file_name"] for c in data_b.analyses}
    assert job_a_resumes.isdisjoint(job_b_resumes)
    print("    [PASS] Job A and Job B candidate records are strictly isolated; no data leaked.")

    print("\n" + "=" * 80)
    print("ALL RUNTIME AI DIFFERENTIATION CHECKS PASSED CLEANLY!")
    print("=" * 80)


if __name__ == "__main__":
    run_differentiation_verification()
