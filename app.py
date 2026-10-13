"""AI-Powered Smart Resume Reviewer - Streamlit Presentation Application.

Coordinates the presentation components without duplicating lower-layer business logic.
Strictly respects all architectural boundaries and privacy policies.
"""

import streamlit as st

from ai.analysis_service import ResumeAnalysisService
from database.connection import get_default_engine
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
from presentation.theme import (
    apply_theme,
    get_svg_icon,
    render_badge,
    render_responsible_use_panel,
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
    layout="wide",
    initial_sidebar_state="expanded",
)

# Apply centralized design system & stylesheet
apply_theme()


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
    # Top Application Header & Responsible-Use Notice
    # -----------------------------------------------------------------------
    st.title("AI-Powered Smart Resume Reviewer")
    st.caption("Evaluate candidate evidence against documented job requirements.")

    # Provider Runtime Mode Status Indicator & Mock Disclosure
    provider_name = batch_service.ai_service.provider.provider_name
    if provider_name == "mock":
        st.warning(
            "Mock AI mode is active. Results are predefined synthetic outputs and do not "
            "represent an actual comparison of the uploaded resume and Job Description."
        )
    elif provider_name == "gep":
        try:
            batch_service.ai_service.provider.validate_configuration()
            st.caption(
                f"Live AI Provider: GEP | Model: `{batch_service.ai_service.provider.model_name}`"
            )
        except Exception as cfg_err:
            st.error(
                f"Live AI Provider (GEP) Configuration Error: {cfg_err}. "
                "Batch analysis will fail until valid credentials are provided in `.env`."
            )

    # -----------------------------------------------------------------------
    # Sidebar: Product Identity, History & Navigation
    # -----------------------------------------------------------------------
    with st.sidebar:
        # Product Identity
        st.markdown(
            '<div style="margin-bottom: 1.25rem;">'
            '<div style="color: #FFFFFF; font-size: 16px; font-weight: 700; letter-spacing: -0.01em;">Smart Resume Reviewer</div>'
            '<div style="color: #94A3B8; font-size: 12px; margin-top: 2px;">AI-assisted candidate evaluation</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        nav_mode = st.radio(
            "Navigation Mode",
            options=["New Evaluation", "Evaluation History"],
            key="sidebar_nav_mode",
            label_visibility="collapsed",
        )

        all_jobs = job_service.list_jobs(limit=100)

        if nav_mode == "New Evaluation":
            if st.button("Start Fresh Evaluation", use_container_width=True):
                clear_job_selection()
                st.rerun()

        elif nav_mode == "Evaluation History":
            if not all_jobs:
                st.caption("No saved evaluations found in database.")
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
                    "Select an evaluation:",
                    options=list(job_labels.keys()),
                    index=default_idx,
                    key="select_saved_job",
                )

                chosen_id = job_labels[selected_job_label]
                if chosen_id != current_id:
                    st.session_state[KEY_CURRENT_JOB_ID] = chosen_id
                    st.session_state[KEY_SELECTED_RESUME_ID] = None
                    st.rerun()

        # Active Job Summary Card & Management Actions
        active_job_id = st.session_state.get(KEY_CURRENT_JOB_ID)
        if active_job_id is not None:
            active_job_obj = next((j for j in all_jobs if j.job_id == active_job_id), None)
            if active_job_obj:
                badge_html = render_badge(active_job_obj.status)
                card_html = (
                    f'<div class="sidebar-job-card">'
                    f'<div class="sidebar-job-title">Evaluation #{active_job_obj.job_id}</div>'
                    f'<div class="sidebar-job-meta">{active_job_obj.job_title or "Untitled Position"}</div>'
                    f'<div style="margin-top:6px; margin-bottom:4px;">{badge_html}</div>'
                    f'<div class="sidebar-job-meta">Total Resumes: {active_job_obj.total_resumes}</div>'
                    f'</div>'
                )
                st.markdown(card_html, unsafe_allow_html=True)

            # Two-Step Deletion Flow
            pending_delete = st.session_state.get(KEY_PENDING_DELETE_JOB_ID)
            if pending_delete == active_job_id:
                st.warning(f"Permanently delete Evaluation #{active_job_id}? All associated data will be removed.")
                col_del, col_cancel = st.columns(2)
                with col_del:
                    if st.button("Confirm Delete", type="primary", use_container_width=True):
                        job_service.delete_job(active_job_id)
                        clear_job_selection()
                        set_flash_message("success", f"Evaluation #{active_job_id} deleted.")
                        st.rerun()
                with col_cancel:
                    if st.button("Cancel", use_container_width=True):
                        st.session_state[KEY_PENDING_DELETE_JOB_ID] = None
                        st.rerun()
            else:
                if st.button("Delete Evaluation", use_container_width=True):
                    st.session_state[KEY_PENDING_DELETE_JOB_ID] = active_job_id
                    st.rerun()

        # Sidebar Footer Notice
        shield_icon = get_svg_icon("shield")
        st.markdown(
            f'<div style="display:flex; align-items:center; gap:6px; margin-top:2rem; color:#94A3B8; font-size:11px;">'
            f'{shield_icon} <span>Human review required</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

    # -----------------------------------------------------------------------
    # Main Workspace Routing
    # -----------------------------------------------------------------------
    current_job_id = st.session_state.get(KEY_CURRENT_JOB_ID)

    if current_job_id is None:
        # Step 1: Render Job Definition Form
        render_job_form(job_service)
        return

    # Load detached presentation data from SQLite
    data = load_presentation_data(current_job_id, engine, job_service)
    if data is None:
        st.warning(f"Job #{current_job_id} was not found or has been deleted.")
        clear_job_selection()
        st.rerun()
        return

    job = data.job

    # Active Job Header Details
    st.markdown(f"## Evaluation #{job.job_id}: {job.job_title or '(Untitled Position)'}")
    status_badge_html = render_badge(job.status)
    st.markdown(
        f'<div style="display:flex; align-items:center; gap:12px; margin-bottom:12px;">'
        f'{status_badge_html} '
        f'<span style="color:#6B7280; font-size:13px;">Created: {job.created_at[:19]}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    with st.expander("View Job Description", expanded=False):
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

        # Step 4: Evaluation Report (PDF)
        st.markdown("---")
        with st.container(border=True):
            st.markdown("### Evaluation Report (PDF)")
            is_eligible, reason = ReportService.is_eligible(job)

            if not is_eligible:
                col_btn, _ = st.columns([1, 2])
                with col_btn:
                    st.button(
                        "Prepare PDF Report",
                        disabled=True,
                        help=reason,
                        use_container_width=True,
                    )
                st.caption(f"Report eligibility: {reason}")
            else:
                prepared_data = st.session_state.get(KEY_PREPARED_REPORT)
                is_valid_cache = (
                    isinstance(prepared_data, dict)
                    and prepared_data.get("job_id") == job.job_id
                    and prepared_data.get("updated_at") == job.updated_at
                )

                if is_valid_cache:
                    st.success("Evaluation report is prepared and ready for download.")
                    col_dl, col_regen = st.columns([2, 1])
                    with col_dl:
                        st.download_button(
                            label=f"Download {prepared_data['file_name']}",
                            data=prepared_data["content"],
                            file_name=prepared_data["file_name"],
                            mime=prepared_data["mime_type"],
                            type="primary",
                            use_container_width=True,
                        )
                    with col_regen:
                        if st.button("Regenerate Report", use_container_width=True):
                            st.session_state[KEY_PREPARED_REPORT] = None
                            st.rerun()
                else:
                    col_prep, _ = st.columns([1, 2])
                    with col_prep:
                        if st.button("Prepare PDF Report", type="primary", use_container_width=True):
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
                        "Prepares a formatted, paginated executive PDF report summarizing "
                        "candidate match analysis, interview questions, and review order."
                    )


if __name__ == "__main__":
    main()
