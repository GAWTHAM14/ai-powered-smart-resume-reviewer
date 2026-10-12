"""Manual Terminal Verification Harness for the AI-Analysis Layer.

Supports interactive multiline terminal input and automated synthetic test scenarios
without requiring Streamlit or external database dependencies.
"""

import argparse
import json
from pathlib import Path
import sys
import uuid
from typing import Optional, Tuple

# Ensure project root is in sys.path when invoked directly as a script
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.analysis_service import ResumeAnalysisService
from ai.config import AISettings, get_ai_settings
from ai.enums import MockScenario
from ai.exceptions import AIError
from ai.models import ResumeAnalysisRequest
from ai.providers.base import LLMProvider
from ai.providers.gep_provider import GEPLLMProvider
from ai.providers.mock_provider import MockLLMProvider

# Synthetic Demonstration Datasets (Strictly Synthetic / No Real Candidate Data)
SYNTHETIC_DATASETS = {
    "good": {
        "scenario": MockScenario.GOOD_MATCH,
        "job_description": (
            "Job Title: Senior Backend Python Engineer\n"
            "Requirements:\n"
            "- 5+ years of production experience in Python.\n"
            "- Deep mastery of asynchronous API frameworks (FastAPI or Starlette).\n"
            "- Strong relational database expertise with PostgreSQL and schema migration tools.\n"
            "- Hands-on containerization experience with Docker.\n"
            "- Familiarity with automated CI/CD pipeline automation."
        ),
        "resume_text": (
            "Candidate: Alex Rivera\n"
            "Professional Summary:\n"
            "Principal Software Engineer with 7 years architecting high-performance backend microservices.\n"
            "Core Competencies: Python, FastAPI, Docker, PostgreSQL, Redis, Kubernetes.\n"
            "Experience:\n"
            "- Led engineering team migrating legacy monolith to Python FastAPI microservices, reducing p99 latency by 45%.\n"
            "- Designed PostgreSQL schemas supporting 20M+ daily records with partition pruning.\n"
            "- Authored Dockerfiles utilizing multi-stage builds for minimal production footprint."
        ),
        "file_name": "alex_rivera_senior_backend.pdf",
    },
    "average": {
        "scenario": MockScenario.AVERAGE_MATCH,
        "job_description": (
            "Job Title: Cloud Data Platform Engineer\n"
            "Requirements:\n"
            "- 4+ years software development experience with Python and SQL.\n"
            "- Cloud infrastructure background on AWS (S3, RDS, IAM).\n"
            "- Container orchestration experience with Kubernetes.\n"
            "- Infrastructure as Code using Terraform.\n"
            "- Distributed streaming data pipeline experience with Apache Kafka."
        ),
        "resume_text": (
            "Candidate: Jordan Lee\n"
            "Professional Summary:\n"
            "Backend Data Engineer with 4 years developing Python ETL scripts and relational SQL data warehouses.\n"
            "Technical Skills: Python, SQL, AWS (S3, RDS, EC2), Apache Kafka, Git.\n"
            "Experience:\n"
            "- Built high-throughput data processing batch jobs in Python connecting to AWS S3 and RDS.\n"
            "- Implemented real-time telemetry streaming ingestion using Apache Kafka producers and consumers.\n"
            "- Collaborated with DevOps team on deployment schedules."
        ),
        "file_name": "jordan_lee_cloud_data.pdf",
    },
    "poor": {
        "scenario": MockScenario.POOR_MATCH,
        "job_description": (
            "Job Title: Senior Embedded Systems & Firmware Engineer\n"
            "Requirements:\n"
            "- 5+ years low-level C++ firmware programming for ARM Cortex microcontrollers.\n"
            "- Real-Time Operating Systems (RTOS, FreeRTOS, or Zephyr).\n"
            "- Automotive serial communication bus protocols (CAN Bus, LIN, SPI, I2C).\n"
            "- Board bring-up and hardware debugging with oscilloscopes and logic analyzers."
        ),
        "resume_text": (
            "Candidate: Morgan Vance\n"
            "Professional Summary:\n"
            "Frontend Web Developer with 3 years building responsive interfaces and interactive websites.\n"
            "Technical Skills: JavaScript, React, HTML5, CSS3, basic C++ from university coursework.\n"
            "Experience:\n"
            "- Developed client-side web applications using React and Redux.\n"
            "- Created REST API mock endpoints in Node.js for client testing.\n"
            "- Completed university coursework in C++ data structures."
        ),
        "file_name": "morgan_vance_web_dev.pdf",
    },
    "malformed": {
        "scenario": MockScenario.MALFORMED,
        "job_description": (
            "Job Title: Software Quality Assurance Engineer\n"
            "Requirements: Python automated testing, Selenium, pytest, API test harnesses, and test reporting."
        ),
        "resume_text": (
            "Candidate: Taylor Smith\n"
            "5 years in QA automation using Python, pytest, and Selenium grid.\n"
            "Managed regression suites and continuous delivery verification gates."
        ),
        "file_name": "taylor_smith_qa.pdf",
    },
    "empty-skills": {
        "scenario": MockScenario.EMPTY_REQUIRED_SKILLS,
        "job_description": (
            "Job Title: General Technology Operations Specialist\n"
            "General role assisting various departments with digital transformation, documentation, and office tech."
        ),
        "resume_text": (
            "Candidate: Sam Brooks\n"
            "Operations coordinator with 4 years facilitating technical documentation, client onboarding, and team training.\n"
            "Experienced with digital workflows and team communications."
        ),
        "file_name": "sam_brooks_ops.pdf",
    },
}


def read_multiline_input(prompt_text: str, end_marker: str = "END") -> str:
    """Prompt the user for multiline terminal input terminated by an end marker line."""
    print(f"\n{prompt_text}")
    print(f"(Type '{end_marker}' on a separate line and press Enter to finish):")
    lines = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == end_marker:
            break
        lines.append(line)
    return "\n".join(lines).strip()


def resolve_provider(scenario_choice: str, settings: AISettings) -> LLMProvider:
    """Construct the appropriate provider instance based on CLI flags."""
    if scenario_choice == "gep":
        return GEPLLMProvider(settings=settings)

    scenario_map = {
        "mock-good": MockScenario.GOOD_MATCH,
        "mock-average": MockScenario.AVERAGE_MATCH,
        "mock-poor": MockScenario.POOR_MATCH,
        "mock-malformed": MockScenario.MALFORMED,
        "mock-empty-skills": MockScenario.EMPTY_REQUIRED_SKILLS,
    }
    selected_scenario = scenario_map.get(scenario_choice, MockScenario.AVERAGE_MATCH)
    return MockLLMProvider(scenario=selected_scenario, model_name=settings.llm_model)


def run_manual_test() -> int:
    """Run interactive or non-interactive AI layer verification."""
    parser = argparse.ArgumentParser(
        description="Manual Terminal Verification Harness for AI-Analysis Layer"
    )
    parser.add_argument(
        "--scenario",
        choices=["mock-good", "mock-average", "mock-poor", "mock-malformed", "mock-empty-skills", "gep"],
        default="mock-average",
        help="LLM provider scenario to run (default: mock-average)",
    )
    parser.add_argument(
        "--sample",
        choices=["good", "average", "poor", "malformed", "empty-skills"],
        default=None,
        help="Run quickly using predefined synthetic scenario data without interactive typing",
    )
    parser.add_argument(
        "--show-prompt",
        action="store_true",
        default=False,
        help="Print the generated prompts (masked by default to preserve privacy)",
    )

    args = parser.parse_args()
    settings = get_ai_settings()

    print("\n" + "=" * 70)
    print(" AI-POWERED SMART RESUME REVIEWER - TERMINAL VERIFICATION HARNESS")
    print("=" * 70)

    # 1. Obtain JD, Resume, and Identifiers
    if args.sample:
        dataset = SYNTHETIC_DATASETS[args.sample]
        scenario_choice = "gep" if args.scenario == "gep" else f"mock-{args.sample}"
        jd_text = dataset["job_description"]
        resume_text = dataset["resume_text"]
        file_name = dataset["file_name"]
        analysis_id = f"an-sample-{uuid.uuid4().hex[:8]}"
        job_id = "sample-job-01"
        resume_id = "sample-res-01"
        print(f"[*] Running synthetic sample scenario: '{args.sample}' (Backend: {scenario_choice})")
    else:
        scenario_choice = args.scenario
        print(f"[*] Configured provider mode: '{scenario_choice}'")

        # Interactive Multiline Input
        jd_text = read_multiline_input("Enter Job Description (minimum 50 characters)")
        resume_text = read_multiline_input("Enter Resume Text (minimum 100 characters)")

        file_name = input("\nEnter Candidate File Name [default: candidate_resume.pdf]: ").strip()
        if not file_name:
            file_name = "candidate_resume.pdf"

        raw_job_id = input("Enter Job ID [default: job-101]: ").strip()
        job_id = raw_job_id if raw_job_id else "job-101"

        raw_res_id = input("Enter Resume ID [default: res-202]: ").strip()
        resume_id = raw_res_id if raw_res_id else "res-202"

        analysis_id = f"an-{uuid.uuid4().hex[:8]}"

    # 2. Build Request Object & Display Safe Summary
    try:
        request = ResumeAnalysisRequest(
            analysis_id=analysis_id,
            job_id=job_id,
            resume_id=resume_id,
            file_name=file_name,
            job_description=jd_text,
            resume_text=resume_text,
            technical_question_count=settings.default_technical_question_count,
            behavioural_question_count=settings.default_behavioural_question_count,
        )
    except Exception as req_err:
        print("\n[!] REQUEST VALIDATION FAILED:")
        print(f"    Error: {req_err}")
        return 1

    provider = resolve_provider(scenario_choice, settings)
    service = ResumeAnalysisService(provider=provider, settings=settings)

    print("\n--- SAFE REQUEST AUDIT SUMMARY ---")
    print(f"Analysis ID       : {request.analysis_id}")
    print(f"Job ID            : {request.job_id}")
    print(f"Resume ID         : {request.resume_id}")
    print(f"File Name         : {request.file_name}")
    print(f"JD Character Count: {len(request.job_description)}")
    print(f"Resume Char Count : {len(request.resume_text)}")
    print(f"Provider Backend  : {provider.provider_name}")
    print(f"Model Identifier  : {provider.model_name}")
    print(f"Prompt Version    : {service.prompt_builder.version}")
    print("----------------------------------")

    if args.show_prompt:
        sys_prompt, usr_prompt = service.prompt_builder.build_prompts(
            request.job_description, request.resume_text
        )
        print("\n[DEBUG] Generated System Prompt:\n", sys_prompt)
        print("\n[DEBUG] Generated User Prompt:\n", usr_prompt)
    else:
        print("[i] Document prompts are masked for candidate privacy (use --show-prompt to view)")

    # 3. Execute Analysis Service
    print("\n[*] Invoking AI-Analysis Orchestration Service...")
    try:
        result = service.analyze(request)
    except AIError as ai_err:
        print("\n" + "!" * 70)
        print(f"[!] AI-LAYER CONTROLLED FAILURE: {type(ai_err).__name__}")
        print(f"    Message : {ai_err.message}")
        if ai_err.cause:
            print(f"    Cause   : {type(ai_err.cause).__name__}: {ai_err.cause}")
        print("!" * 70)
        return 1
    except Exception as unk_err:
        print(f"\n[!] Unexpected Error: {type(unk_err).__name__}: {unk_err}")
        return 1

    # 4. Display Final Structured Result
    print("\n" + "=" * 70)
    print(" ANALYSIS COMPLETED SUCCESSFULLY")
    print("=" * 70)
    print(f"Status                           : {result.status}")
    print(f"Calculated Match Percentage (POC): {result.calculated_skill_match_percentage}%")
    print(f"LLM Semantic Percentage Estimate : {result.llm_skill_match_percentage}%")
    print(f"Fit Category                     : {result.fit_category}")
    print(f"Justification                    : {result.justification}")
    print("\n--- Detected & Matched Skills ---")
    print(f"Required Skills ({len(result.required_skills)}) : {', '.join(result.required_skills) if result.required_skills else 'None'}")
    print(f"Matching Skills ({len(result.matching_skills)}) : {', '.join(result.matching_skills) if result.matching_skills else 'None'}")
    print(f"Missing Skills  ({len(result.missing_skills)}) : {', '.join(result.missing_skills) if result.missing_skills else 'None'}")

    print("\n--- Tailored Interview Questions ---")
    print(f"Technical Questions ({len(result.technical_questions)}):")
    for idx, q in enumerate(result.technical_questions, 1):
        print(f"  {idx}. {q}")

    print(f"\nBehavioural Questions ({len(result.behavioural_questions)}):")
    for idx, q in enumerate(result.behavioural_questions, 1):
        print(f"  {idx}. {q}")

    if result.warnings:
        print("\n--- Warnings ---")
        for w in result.warnings:
            print(f"  [!] {w}")

    print("\n--- Serialized JSON Contract (Persistence Layer Ready) ---")
    print(result.model_dump_json(indent=2))
    print("=" * 70)

    return 0


if __name__ == "__main__":
    sys.exit(run_manual_test())
