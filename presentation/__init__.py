"""Presentation layer package exports."""

from presentation.candidate_renderer import render_candidate_detail
from presentation.comparison_renderer import render_comparison_panel
from presentation.data_loader import PresentationJobData, load_presentation_data
from presentation.error_renderer import render_error_panel
from presentation.job_form import render_job_form
from presentation.session_state import (
    KEY_ANALYSIS_RUNNING,
    KEY_CURRENT_JOB_ID,
    KEY_FILTER_FIT_CATEGORY,
    KEY_FLASH_MESSAGE,
    KEY_PENDING_DELETE_JOB_ID,
    KEY_PREPARED_REPORT,
    KEY_SELECTED_RESUME_ID,
    KEY_SORT_ORDER,
    clear_job_selection,
    init_session_state,
    pop_flash_message,
    set_flash_message,
)
from presentation.theme import (
    DESIGN_TOKENS,
    apply_theme,
    get_svg_icon,
    render_badge,
    render_responsible_use_panel,
    render_skill_chip,
)
from presentation.upload_panel import render_upload_panel

__all__ = [
    "init_session_state",
    "set_flash_message",
    "pop_flash_message",
    "clear_job_selection",
    "render_job_form",
    "render_upload_panel",
    "render_comparison_panel",
    "render_candidate_detail",
    "render_error_panel",
    "load_presentation_data",
    "PresentationJobData",
    "KEY_CURRENT_JOB_ID",
    "KEY_SELECTED_RESUME_ID",
    "KEY_ANALYSIS_RUNNING",
    "KEY_FILTER_FIT_CATEGORY",
    "KEY_SORT_ORDER",
    "KEY_FLASH_MESSAGE",
    "KEY_PENDING_DELETE_JOB_ID",
    "KEY_PREPARED_REPORT",
    "DESIGN_TOKENS",
    "apply_theme",
    "get_svg_icon",
    "render_badge",
    "render_skill_chip",
    "render_responsible_use_panel",
]
