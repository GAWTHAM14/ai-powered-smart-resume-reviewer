"""Candidate comparison table and summary metrics renderer.

Enforces refinements 10, 12, and 16:
- Displays only persisted successful analyses.
- Clearly labels sorting as 'Review order' or 'Sort results' (never 'Rank' or 'Shortlist').
- Displays prominent responsible-use disclaimers.
- Treats model-generated values safely without unsafe HTML.
"""

from typing import Any, Dict, List
import streamlit as st

from presentation.session_state import (
    KEY_FILTER_FIT_CATEGORY,
    KEY_SELECTED_RESUME_ID,
    KEY_SORT_ORDER,
)
from services.models import JobSummary


def render_comparison_panel(
    job: JobSummary,
    analyses: List[Dict[str, Any]],
    failed_count: int,
) -> None:
    """Render the candidate evaluation overview, metrics, and comparison table."""
    st.markdown("---")
    st.markdown("### 📊 Candidate Evaluation Overview")

    # Refinement 16: Responsible-use disclaimer near results
    st.info(
        "⚖️ **Responsible-Use Notice**: This application provides AI-assisted screening insights. "
        "Final hiring, shortlisting, and rejection decisions require human review. "
        "Skill-match percentages and fit categories must not be used as the sole basis for an employment decision."
    )

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Resumes", job.total_resumes)
    with col2:
        st.metric("Completed Evaluations", len(analyses))
    with col3:
        st.metric("Incomplete / Failed", failed_count)
    with col4:
        st.metric("Batch Status", str(job.status))

    if not analyses:
        st.caption("No completed candidate analyses to display for this job yet.")
        return

    st.markdown("#### 📑 Evaluated Candidates Comparison")
    st.caption("Sorting is provided for review convenience only and does not indicate final candidate ranking.")

    # Controls: Filter & Sort (Refinement 10)
    ctrl_col1, ctrl_col2 = st.columns([1, 1])
    with ctrl_col1:
        fit_filter = st.selectbox(
            "Filter by Fit Category",
            options=["All", "Good Match", "Average Match", "Poor Match"],
            index=["All", "Good Match", "Average Match", "Poor Match"].index(
                st.session_state.get(KEY_FILTER_FIT_CATEGORY, "All")
            ),
            key="select_filter_fit",
        )
        st.session_state[KEY_FILTER_FIT_CATEGORY] = fit_filter

    with ctrl_col2:
        sort_order = st.selectbox(
            "Review Order (Sort Results)",
            options=["Score: High to Low", "Score: Low to High", "Candidate File Name"],
            index=["Score: High to Low", "Score: Low to High", "Candidate File Name"].index(
                st.session_state.get(KEY_SORT_ORDER, "Score: High to Low")
            ),
            key="select_sort_order",
        )
        st.session_state[KEY_SORT_ORDER] = sort_order

    # Filter analyses
    filtered = analyses
    if fit_filter != "All":
        filtered = [a for a in filtered if a.get("fit_category") == fit_filter]

    # Sort analyses
    if sort_order == "Score: High to Low":
        sorted_analyses = sorted(filtered, key=lambda x: x.get("skill_match_percentage", 0), reverse=True)
    elif sort_order == "Score: Low to High":
        sorted_analyses = sorted(filtered, key=lambda x: x.get("skill_match_percentage", 0), reverse=False)
    else:
        sorted_analyses = sorted(filtered, key=lambda x: str(x.get("file_name", "")).lower())

    # Build comparison rows
    comparison_rows = []
    for item in sorted_analyses:
        matching_count = len(item.get("matching_skills", []))
        missing_count = len(item.get("missing_skills", []))
        fit_cat = item.get("fit_category", "Unknown")

        # Visual indicator
        fit_badge = f"🟢 {fit_cat}" if "Good" in fit_cat else (f"🟡 {fit_cat}" if "Average" in fit_cat else f"🔴 {fit_cat}")

        comparison_rows.append(
            {
                "Resume ID": item.get("resume_id"),
                "Candidate File Name": item.get("file_name"),
                "Skill Match": f"{item.get('skill_match_percentage')}%",
                "Fit Category": fit_badge,
                "Matched Skills": matching_count,
                "Missing Skills": missing_count,
                "Status": "COMPLETED",
            }
        )

    st.dataframe(comparison_rows, use_container_width=True, hide_index=True)

    # Candidate selection for deep drill-down
    candidate_options = {
        f"Resume #{a.get('resume_id')} - {a.get('file_name')} ({a.get('skill_match_percentage')}%)": a.get("resume_id")
        for a in sorted_analyses
    }

    selected_label = st.selectbox(
        "🔍 Select a candidate to inspect detailed evidence and interview questions:",
        options=list(candidate_options.keys()),
        key="candidate_drilldown_selector",
    )

    if selected_label:
        st.session_state[KEY_SELECTED_RESUME_ID] = candidate_options[selected_label]
