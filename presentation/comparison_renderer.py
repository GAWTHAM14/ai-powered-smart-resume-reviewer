"""Candidate comparison table and summary metrics renderer.

Enforces refinements:
- Displays only persisted successful analyses.
- Clearly labels sorting as 'Review order' or 'Sort results' (never 'Rank' or 'Shortlist').
- Displays prominent responsible-use disclaimers without decorative emojis.
- Native st.container(border=True) with clean typography and secondary technical identifiers.
- Unambiguous candidate selector mapping to resume_id.
"""

from typing import Any, Dict, List
import streamlit as st

from presentation.session_state import (
    KEY_FILTER_FIT_CATEGORY,
    KEY_SELECTED_RESUME_ID,
    KEY_SORT_ORDER,
)
from presentation.theme import render_responsible_use_panel
from services.models import JobSummary


def render_comparison_panel(
    job: JobSummary,
    analyses: List[Dict[str, Any]],
    failed_count: int,
) -> None:
    """Render the candidate evaluation overview, metrics, and comparison table."""
    st.markdown("## Candidate Evaluation Overview")

    # Responsible-use panel
    render_responsible_use_panel()

    # Summary KPI metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Resumes", job.total_resumes)
    with col2:
        st.metric("Successfully Analysed", len(analyses))
    with col3:
        st.metric("Processing Failures", failed_count)
    with col4:
        st.metric("Job Status", str(job.status))

    if not analyses:
        st.caption("No completed candidate analyses to display for this job yet.")
        return

    st.markdown("### Candidate Comparison")
    st.caption("Sorting is provided for review convenience only and does not represent a candidate ranking or hiring recommendation.")

    # Controls: Filter & Sort
    ctrl_col1, ctrl_col2 = st.columns(2)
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

    # Build comparison rows with clean business columns and secondary resume ID
    comparison_rows = []
    for item in sorted_analyses:
        matching_count = len(item.get("matching_skills", []))
        missing_count = len(item.get("missing_skills", []))
        fit_cat = item.get("fit_category", "Unknown")

        comparison_rows.append(
            {
                "Candidate File": item.get("file_name"),
                "Skill Match": f"{item.get('skill_match_percentage')}%",
                "Fit Category": fit_cat,
                "Matched Skills": matching_count,
                "Missing Skills": missing_count,
                "Status": "COMPLETED",
                "Resume ID": item.get("resume_id"),
            }
        )

    st.dataframe(comparison_rows, use_container_width=True, hide_index=True)

    # Candidate selection for deep drill-down
    analysis_by_id: Dict[int, Dict[str, Any]] = {
        a["resume_id"]: a for a in sorted_analyses if a.get("resume_id") is not None
    }
    candidate_ids = list(analysis_by_id.keys())

    if not candidate_ids:
        return

    # Check for duplicate file names to add disambiguator if needed
    file_names = [a.get("file_name") for a in sorted_analyses]
    has_duplicate_names = len(file_names) != len(set(file_names))

    def format_candidate_option(rid: int) -> str:
        cand = analysis_by_id[rid]
        name = cand.get("file_name", "Unknown")
        pct = cand.get("skill_match_percentage", 0)
        cat = cand.get("fit_category", "Unknown")
        if has_duplicate_names:
            return f"{name} (ID #{rid}) — {pct}% — {cat}"
        return f"{name} — {pct}% — {cat}"

    # Determine default index
    current_selected = st.session_state.get(KEY_SELECTED_RESUME_ID)
    default_idx = 0
    if current_selected in candidate_ids:
        default_idx = candidate_ids.index(current_selected)

    selected_rid = st.selectbox(
        "View candidate details",
        options=candidate_ids,
        index=default_idx,
        format_func=format_candidate_option,
        key="candidate_drilldown_selector",
    )

    if selected_rid is not None:
        st.session_state[KEY_SELECTED_RESUME_ID] = selected_rid
