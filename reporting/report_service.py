"""High-level reporting service coordinator.

Coordinates the reporting pipeline:
1. Validates eligibility for the target Job.
2. Extracts detached ReportInput data via ReportingDataService.
3. Generates in-memory ReportOutput via PdfReportGenerator.
4. Provides lightweight eligibility checks for UI button states.
"""

from typing import Optional, Tuple
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from database.enums import JobStatus
from reporting.data_service import ReportingDataService
from reporting.models import ReportInput, ReportOutput
from reporting.pdf_generator import PdfReportGenerator
from services.models import JobSummary


class ReportService:
    """Application service orchestrating PDF evaluation report generation."""

    def __init__(
        self,
        session_factory: sessionmaker[Session] | Engine,
        data_service: Optional[ReportingDataService] = None,
        pdf_generator: Optional[PdfReportGenerator] = None,
    ) -> None:
        self.session_factory = session_factory
        self.data_service = data_service or ReportingDataService(session_factory)
        self.pdf_generator = pdf_generator or PdfReportGenerator()

    @staticmethod
    def is_eligible(job: JobSummary) -> Tuple[bool, str]:
        """Check whether a job is eligible for PDF report generation per refinement 11.

        Returns:
            Tuple of (is_eligible, explanation_reason).
        """
        status_val = str(job.status)
        if status_val not in (JobStatus.COMPLETED.value, JobStatus.PARTIALLY_COMPLETED.value):
            return (
                False,
                f"Reports can only be generated for COMPLETED or PARTIALLY_COMPLETED jobs (current status: {status_val}).",
            )

        if job.completed_analyses < 1:
            return (
                False,
                "Job has no completed candidate analyses to report.",
            )

        return (True, "Eligible for PDF report generation.")

    def generate_report_for_job(self, job_id: int) -> ReportOutput:
        """Execute end-to-end PDF report generation for a job.

        Args:
            job_id: Database Job primary key identifier.

        Returns:
            ReportOutput containing in-memory PDF bytes, MIME type, and safe filename.

        Raises:
            ReportJobNotFoundError: If job does not exist.
            ReportNotEligibleError: If job status is not eligible.
            NoSuccessfulAnalysesError: If job has 0 completed analyses.
            ReportDataError: If data validation fails.
            PDFGenerationError: If PDF rendering fails.
        """
        report_input: ReportInput = self.data_service.get_report_data(job_id)
        return self.pdf_generator.generate(report_input)
