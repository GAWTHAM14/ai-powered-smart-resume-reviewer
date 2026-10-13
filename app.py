"""AI-Powered Smart Resume Reviewer - Streamlit Presentation Application.

Coordinates the presentation components without duplicating lower-layer business logic.
Strictly respects all architectural boundaries and privacy policies.
"""

import streamlit as st

from ai.analysis_service import ResumeAnalysisService
from database.connection import get_default_engine
from database.enums import JobStatus
from database.initialization import init_db
from document_processing.service import DocumentProcessingService
from presentation.candidate_renderer import render_candidate_detail
from presentation.comparison_renderer import render_comparison_panel
from presentation.data_loader import load_presentation_data
from presentation.error_renderer import render_error_panel
from presentation.job_form import render_job_form
from presentation.session_state import (
    KEY_CURRENT_JOB_ID,
    KEY_PENDING_DELETE_JOB_ID,
    KEY_PREPARED_REPORT,
    KEY_SELECTED_RESUME_ID,
    clear_job_selection,
    init_session_state,
    pop_flash_message,
    set_flash_message,
)
from presentation.upload_panel import render_upload_panel
from reporting.report_service import ReportService
from services.batch_analysis_service import BatchAnalysisService
from services.job_service import JobService


# ---------------------------------------------------------------------------
# App Scaffolding & Service Singletons
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="AI-Powered Smart Resume Reviewer",
    page_icon="📄",
    layout="wide",
)


@st.cache_resource
def get_application_services():
    """Initialize database and stateless service singletons."""
    engine = get_default_engine()
    init_db(engine)

    job_service = JobService(session_factory=engine)
    doc_service = DocumentProcessingService()
    ai_service = ResumeAnalysisService()
    batch_service = BatchAnalysisService(
        doc_service=doc_service,
        ai_service=ai_service,
        session_factory=engine,
    )
    report_service = ReportService(session_factory=engine)

    return engine, job_service, batch_service, report_service


def main():
    """Main Streamlit execution coordinator."""
    init_session_state()
    engine, job_service, batch_service, report_service = get_application_services()

    # Flash messages
    flash = pop_flash_message()
    if flash:
        if flash["type"] == "success":
            st.success(flash["text"])
        elif flash["type"] == "warning":
            st.warning(flash["text"])
        elif flash["type"] == "error":
            st.error(flash["text"])
        else:
            st.info(flash["text"])

    # -----------------------------------------------------------------------
    # Top Banner & Human-in-the-Loop Responsible-Use Notice (Refinement 16)
    # -----------------------------------------------------------------------
    st.title("📄 AI-Powered Smart Resume Reviewer")
    st.markdown(
        "> ⚖️ **Responsible-Use Notice**: This application provides AI-assisted screening insights. "
        "Final hiring, shortlisting, and rejection decisions require human review. "
        "Skill-match percentages and fit categories must not be used as the sole basis for an employment decision."
    )

    # Provider Runtime Mode Status Indicator & Mock Disclosure (Requirement 5)
    provider_name = batch_service.ai_service.provider.provider_name
    if provider_name == "mock":
        st.warning(
            "⚠️ **Mock AI mode is active.** Results are predefined synthetic outputs and do not "
            "represent an actual comparison of the uploaded resume and Job Description."
        )
    elif provider_name == "gep":
        try:
            batch_service.ai_service.provider.validate_configuration()
            st.caption(
                f"🤖 **Live AI Provider:** GEP | **Model:** `{batch_service.ai_service.provider.model_name}`"
            )
        except Exception as cfg_err:
            st.error(
                f"❌ **Live AI Provider (GEP) Configuration Error:** {cfg_err}. "
                "Batch analysis will fail until valid credentials are provided in `.env`."
            )

    # -----------------------------------------------------------------------
    # Sidebar: Job History & Navigation
    # -----------------------------------------------------------------------
    with st.sidebar:
        st.header("🗂️ Job Evaluation History")

        nav_mode = st.radio(
            "Navigation",
            options=["➕ Create New Job", "📂 Saved Jobs"],
            key="sidebar_nav_mode",
        )

        all_jobs = job_service.list_jobs(limit=100)

        if nav_mode == "➕ Create New Job":
            if st.button("➕ Start Fresh Evaluation", use_container_width=True):
                clear_job_selection()
                st.rerun()

        elif nav_mode == "📂 Saved Jobs":
            if not all_jobs:
                st.caption("No saved job evaluations found in SQLite.")
            else:
                job_labels = {
                    f"#{j.job_id}: {j.job_title or '(Untitled)'} [{j.status}]": j.job_id
                    for j in all_jobs
                }

                current_id = st.session_state.get(KEY_CURRENT_JOB_ID)
                default_idx = 0
                if current_id is not None:
                    for idx, j_id in enumerate(job_labels.values()):
                        if j_id == current_id:
                            default_idx = idx
                            break

                selected_job_label = st.selectbox(
                    "Select a Job Evaluation:",
                    options=list(job_labels.keys()),
                    index=default_idx,
                    key="select_saved_job",
                )

                chosen_id = job_labels[selected_job_label]
                if chosen_id != current_id:
                    st.session_state[KEY_CURRENT_JOB_ID] = chosen_id
                    st.session_state[KEY_SELECTED_RESUME_ID] = None
                    st.rerun()

        # Selected Job Actions (Deletion Flow - Refinement 14)
        active_job_id = st.session_state.get(KEY_CURRENT_JOB_ID)
        if active_job_id is not None:
            st.markdown("---")
            st.markdown(f"**Active Job:** #{active_job_id}")

            pending_delete = st.session_state.get(KEY_PENDING_DELETE_JOB_ID)
            if pending_delete == active_job_id:
                st.warning(
                    f"⚠️ Permanently delete Job #{active_job_id}? All associated resume records "
                    "and candidate analyses will be deleted."
                )
                col_del, col_cancel = st.columns(2)
                with col_del:
                    if st.button("Confirm Delete", type="primary", use_container_width=True):
                        job_service.delete_job(active_job_id)
                        clear_job_selection()
                        set_flash_message("success", f"Job #{active_job_id} deleted.")
                        st.rerun()
                with col_cancel:
                    if st.button("Cancel", use_container_width=True):
                        st.session_state[KEY_PENDING_DELETE_JOB_ID] = None
                        st.rerun()
            else:
                if st.button("🗑️ Delete Job", use_container_width=True):
                    st.session_state[KEY_PENDING_DELETE_JOB_ID] = active_job_id
                    st.rerun()

    # -----------------------------------------------------------------------
    # Main Workspace Routing
    # -----------------------------------------------------------------------
    current_job_id = st.session_state.get(KEY_CURRENT_JOB_ID)

    if current_job_id is None:
        # Step 1: Render Job Definition Form
        render_job_form(job_service)
        return

    # Load detached presentation data from SQLite (Refinement 8)
    data = load_presentation_data(current_job_id, engine, job_service)
    if data is None:
        st.warning(f"Job #{current_job_id} was not found or has been deleted.")
        clear_job_selection()
        st.rerun()
        return

    job = data.job

    # Job Header Details
    st.subheader(f"📌 Job #{job.job_id}: {job.job_title or '(Untitled Position)'}")
    status_color = "green" if job.status == JobStatus.COMPLETED else ("orange" if job.status == JobStatus.PARTIALLY_COMPLETED else "blue")
    st.markdown(f"**Status:** :{status_color}[{job.status}] | **Created:** {job.created_at[:19]}")

    with st.expander("📖 View Job Description", expanded=False):
        st.write(job.job_description)

    # Step 2: Upload Panel (Only active if CREATED, otherwise read-only review mode)
    render_upload_panel(job, batch_service)

    # Step 3: Comparison Dashboard & Candidate Drill-Down
    if data.analyses or data.failed_resumes:
        render_comparison_panel(job, data.analyses, len(data.failed_resumes))

        if data.analyses:
            render_candidate_detail(data.analyses, st.session_state.get(KEY_SELECTED_RESUME_ID))

        if data.failed_resumes:
            render_error_panel(data.failed_resumes)

        # Step 4: Layer 5 Evaluation Report (PDF)
        st.markdown("---")
        st.subheader("📄 Evaluation Report (PDF)")
        is_eligible, reason = ReportService.is_eligible(job)

        if not is_eligible:
            st.button(
                "📄 Prepare PDF Report",
                disabled=True,
                help=reason,
                use_container_width=True,
            )
            st.caption(f"ℹ️ {reason}")
        else:
            prepared_data = st.session_state.get(KEY_PREPARED_REPORT)
            is_valid_cache = (
                isinstance(prepared_data, dict)
                and prepared_data.get("job_id") == job.job_id
                and prepared_data.get("updated_at") == job.updated_at
            )

            if is_valid_cache:
                st.success("✅ Evaluation report is prepared and ready for download.")
                col_dl, col_regen = st.columns([2, 1])
                with col_dl:
                    st.download_button(
                        label=f"⬇️ Download {prepared_data['file_name']}",
                        data=prepared_data["content"],
                        file_name=prepared_data["file_name"],
                        mime=prepared_data["mime_type"],
                        type="primary",
                        use_container_width=True,
                    )
                with col_regen:
                    if st.button("🔄 Regenerate Report", use_container_width=True):
                        st.session_state[KEY_PREPARED_REPORT] = None
                        st.rerun()
            else:
                if st.button("📄 Prepare PDF Report", type="primary", use_container_width=True):
                    with st.spinner("Generating executive PDF evaluation report..."):
                        try:
                            output = report_service.generate_report_for_job(job.job_id)
                            st.session_state[KEY_PREPARED_REPORT] = {
                                "job_id": job.job_id,
                                "updated_at": job.updated_at,
                                "content": output.content,
                                "file_name": output.file_name,
                                "mime_type": output.mime_type,
                            }
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Failed to generate evaluation report: {str(exc)}")
                st.caption(
                    "ℹ️ Prepares a formatted, paginated executive PDF report summarizing "
                    "candidate match analysis, interview questions, and review order."
                )


if __name__ == "__main__":
    main()
