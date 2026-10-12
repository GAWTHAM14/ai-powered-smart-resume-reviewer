"""Session state management and initialization for the Streamlit UI.

Strictly preserves architectural refinement 3:
Session state holds only UI coordinates, filters, and transient flags.
Persisted business data (Job records, candidate analyses) are never duplicated here.
"""

from typing import Any, Dict, Optional
import streamlit as st

# Session state keys
KEY_CURRENT_JOB_ID = "current_job_id"
KEY_SELECTED_RESUME_ID = "selected_resume_id"
KEY_ANALYSIS_RUNNING = "analysis_running"
KEY_FILTER_FIT_CATEGORY = "filter_fit_category"
KEY_SORT_ORDER = "sort_order"
KEY_FLASH_MESSAGE = "flash_message"
KEY_PENDING_DELETE_JOB_ID = "pending_delete_job_id"
KEY_PREPARED_REPORT = "prepared_report"


def init_session_state() -> None:
    """Initialize all allowed transient session-state values with defaults."""
    if KEY_CURRENT_JOB_ID not in st.session_state:
        st.session_state[KEY_CURRENT_JOB_ID] = None

    if KEY_PREPARED_REPORT not in st.session_state:
        st.session_state[KEY_PREPARED_REPORT] = None

    if KEY_SELECTED_RESUME_ID not in st.session_state:
        st.session_state[KEY_SELECTED_RESUME_ID] = None

    if KEY_ANALYSIS_RUNNING not in st.session_state:
        st.session_state[KEY_ANALYSIS_RUNNING] = False

    if KEY_FILTER_FIT_CATEGORY not in st.session_state:
        st.session_state[KEY_FILTER_FIT_CATEGORY] = "All"

    if KEY_SORT_ORDER not in st.session_state:
        st.session_state[KEY_SORT_ORDER] = "Score: High to Low"

    if KEY_FLASH_MESSAGE not in st.session_state:
        st.session_state[KEY_FLASH_MESSAGE] = None

    if KEY_PENDING_DELETE_JOB_ID not in st.session_state:
        st.session_state[KEY_PENDING_DELETE_JOB_ID] = None


def set_flash_message(message_type: str, text: str) -> None:
    """Set a transient notification banner (e.g. success, error, info)."""
    st.session_state[KEY_FLASH_MESSAGE] = {"type": message_type, "text": text}


def pop_flash_message() -> Optional[Dict[str, str]]:
    """Retrieve and clear the transient notification banner."""
    msg = st.session_state.get(KEY_FLASH_MESSAGE)
    st.session_state[KEY_FLASH_MESSAGE] = None
    return msg


def clear_job_selection() -> None:
    """Reset the current job and any active resume selection."""
    st.session_state[KEY_CURRENT_JOB_ID] = None
    st.session_state[KEY_SELECTED_RESUME_ID] = None
    st.session_state[KEY_PENDING_DELETE_JOB_ID] = None
    st.session_state[KEY_PREPARED_REPORT] = None
