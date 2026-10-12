"""Job creation form component for the Streamlit UI.

Enforces refinement 7:
- Job Title is optional.
- Minimum 50-character JD requirement is validated through JobService.
- Successful creation transitions current_job_id and prevents duplicate submissions.
"""

import streamlit as st
from document_processing.exceptions import JobDescriptionValidationError
from presentation.session_state import KEY_CURRENT_JOB_ID, set_flash_message
from services.job_service import JobService


def render_job_form(job_service: JobService) -> None:
    """Render the Job Definition panel for creating a new evaluation batch."""
    st.markdown("### 📋 Create New Job Evaluation")
    st.markdown(
        "Define the target position and Job Description. Resumes will be evaluated "
        "against the specific requirements evidenced in this text."
    )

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

        char_count = len(job_description.strip())
        if char_count < 50:
            st.caption(f"📏 Characters: {char_count} / Minimum: 50 (Needs {max(0, 50 - char_count)} more)")
        else:
            st.caption(f"✅ Characters: {char_count} (Satisfies minimum length)")

        submitted = st.form_submit_button(
            "💾 Register Job Evaluation",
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
            except Exception as exc:
                st.error(f"Failed to create job: An unexpected error occurred.")
