"""Job creation form component for the Streamlit UI.

Enforces refinements:
- Job Title is optional.
- Minimum 50-character JD requirement is validated through JobService.
- Successful creation transitions current_job_id and prevents duplicate submissions.
- Uses native st.container(border=True) and clean typography without decorative emojis.
- Accurately states submission-time character validation rather than claiming a live counter.
"""

import streamlit as st
from document_processing.exceptions import JobDescriptionValidationError
from presentation.session_state import KEY_CURRENT_JOB_ID, set_flash_message
from services.job_service import JobService


def render_job_form(job_service: JobService) -> None:
    """Render the Job Definition panel for creating a new evaluation batch."""
    st.markdown("## Create a new evaluation")
    st.markdown(
        "Define the target role and Job Description before uploading candidate resumes. "
        "Resumes will be evaluated against the specific requirements evidenced in this text."
    )

    with st.container(border=True):
        st.markdown("### Step 1: Job Details")

        with st.form("new_job_form", clear_on_submit=True):
            job_title = st.text_input(
                "Job Title (Optional)",
                placeholder="e.g. Senior Backend Engineer",
                help="Optional identifier for reporting and organizational filtering.",
            )

            job_description = st.text_area(
                "Job Description (Minimum 50 characters required) *",
                placeholder="Paste the complete job description, responsibilities, and skill requirements here...",
                height=220,
                help="Must contain at least 50 characters describing role expectations.",
            )

            st.caption("Validation requirement: Minimum 50 characters required upon submission.")

            col_submit, _ = st.columns([1, 2])
            with col_submit:
                submitted = st.form_submit_button(
                    "Register Job Evaluation",
                    type="primary",
                    use_container_width=True,
                )

            if submitted:
                cleaned_jd = job_description.strip()
                if len(cleaned_jd) < 50:
                    st.error("Job Description must be at least 50 characters long.")
                    return

                try:
                    summary = job_service.create_job(
                        job_description=cleaned_jd,
                        job_title=job_title.strip() if job_title else None,
                    )
                    st.session_state[KEY_CURRENT_JOB_ID] = summary.job_id
                    set_flash_message(
                        "success",
                        f"Job #{summary.job_id} successfully created and ready for resume upload.",
                    )
                    st.rerun()
                except JobDescriptionValidationError as val_err:
                    st.error(f"Validation error: {val_err}")
                except Exception:
                    st.error("Failed to create job: An unexpected error occurred.")
