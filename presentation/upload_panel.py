"""Resume document upload and batch execution panel.

Enforces refinements 1, 4, 5, and 6:
- Converts Streamlit UploadedFile to DocumentInput strictly at the UI boundary.
- Renders the active execution trigger ONLY when Job status is CREATED.
- Prevents duplicate submissions and guards analysis_running state in a try/finally block.
- Uses honest spinner without fabricated progress percentages.
"""

from typing import List
import streamlit as st

from database.enums import JobStatus
from document_processing.models import DocumentInput
from presentation.session_state import KEY_ANALYSIS_RUNNING, set_flash_message
from services.batch_analysis_service import BatchAnalysisService
from services.exceptions import (
    BatchOrchestrationError,
    BatchSizeError,
    JobNotProcessableError,
)
from services.models import BatchAnalysisRequest, JobSummary


def render_upload_panel(
    job: JobSummary,
    batch_service: BatchAnalysisService,
) -> None:
    """Render the resume upload panel and batch execution controls."""
    st.markdown("### 📄 Upload Candidate Resumes")
    st.markdown("Upload between **1 and 5** resumes in **PDF** or **TXT** format.")

    # Refinement 6: Only CREATED jobs allow upload and analysis
    if job.status != JobStatus.CREATED:
        st.info(
            f"ℹ️ This job is currently in **{job.status}** status (read-only review mode). "
            "Batch analysis can only be executed once per job evaluation."
        )
        return

    uploaded_files = st.file_uploader(
        "Select Resume Files (PDF or TXT)",
        type=["pdf", "txt"],
        accept_multiple_files=True,
        key=f"uploader_job_{job.job_id}",
        help="Upload 1 to 5 resumes. Scanned or image-only PDFs require text OCR which is out of scope.",
    )

    file_count = len(uploaded_files) if uploaded_files else 0

    # Display staging overview table
    if file_count > 0:
        st.markdown(f"**Staged Files ({file_count} / 5):**")
        file_rows = []
        for idx, f in enumerate(uploaded_files, start=1):
            size_kb = f.size / 1024
            file_rows.append({"#": idx, "File Name": f.name, "Size (KB)": f"{size_kb:.1f}", "Type": f.type or "Unknown"})
        st.dataframe(file_rows, use_container_width=True, hide_index=True)

        if file_count > 5:
            st.error(f"⚠️ Batch size limit exceeded: You uploaded {file_count} files. Maximum permitted is 5.")
    else:
        st.caption("No files uploaded yet. Select 1 to 5 PDF or TXT files to proceed.")

    # Action trigger button
    is_running = st.session_state.get(KEY_ANALYSIS_RUNNING, False)
    is_button_disabled = is_running or file_count < 1 or file_count > 5

    if batch_service.ai_service.provider.provider_name == "mock":
        st.warning(
            "⚠️ Mock AI mode is active. Results are predefined synthetic outputs and do not "
            "represent an actual comparison of the uploaded resume and Job Description."
        )

    start_button = st.button(
        "🚀 Start Batch AI Analysis" if not is_running else "⏳ Analysis in Progress...",
        type="primary",
        disabled=is_button_disabled,
        use_container_width=True,
    )

    if start_button:
        # Refinement 4: Guard against duplicate submission
        st.session_state[KEY_ANALYSIS_RUNNING] = True

        try:
            # Refinement 5: Convert UploadedFile to DocumentInput strictly at UI boundary
            doc_inputs: List[DocumentInput] = []
            for uf in uploaded_files:
                doc_inputs.append(
                    DocumentInput(
                        file_name=uf.name,
                        content=uf.getvalue(),
                        content_type=uf.type,
                        reported_file_size=uf.size,
                    )
                )

            request = BatchAnalysisRequest(
                job_id=job.job_id,
                files=doc_inputs,
            )

            # Refinement 1: Honest spinner without fabricated 0-100 progress bars
            with st.spinner("Processing resumes. This may take a few moments..."):
                result = batch_service.process_batch(request)

            set_flash_message(
                "success" if result.final_job_status == JobStatus.COMPLETED else "warning",
                f"Batch completed: {result.successful_count} succeeded, {result.failed_count} failed. "
                f"Final status: {result.final_job_status}.",
            )
            st.rerun()

        except JobNotProcessableError as jnp_err:
            st.error(f"Cannot process job: {jnp_err}")
        except BatchSizeError as bs_err:
            st.error(f"Batch size error: {bs_err}")
        except BatchOrchestrationError as orch_err:
            st.error(f"Orchestration error: {orch_err}")
        except Exception as exc:
            st.error("An unexpected error occurred during batch execution. Please try again.")
        finally:
            st.session_state[KEY_ANALYSIS_RUNNING] = False
