"""Renderer for failed / incomplete resume document auditing.

Enforces refinements 13 and 20:
- Displays failed resumes separately from completed candidate analyses.
- Never labels a failure as 'Poor Match', '0% Match', or 'Candidate Rejection'.
- Shows only file name, safe processing stage, safe error code, and user-facing remediation advice.
- Completely avoids stack traces, database internals, and raw document contents.
"""

from typing import Any, Dict, List
import streamlit as st


def render_error_panel(failed_resumes: List[Dict[str, Any]]) -> None:
    """Render the audit table for failed or incomplete resume documents."""
    if not failed_resumes:
        return

    st.markdown("---")
    st.markdown("### ⚠️ Incomplete / Failed Resume Documents")
    st.caption(
        "The following files could not be evaluated due to document validation, extraction, or processing issues. "
        "These items are isolated and not included in candidate scoring or fit assessments."
    )

    failure_rows = []
    for item in failed_resumes:
        failure_rows.append(
            {
                "File Name": item.get("file_name", "Unknown"),
                "Failure Stage": item.get("error_stage", "UNKNOWN"),
                "Status": item.get("extraction_status") or item.get("analysis_status"),
                "User Remediation Advice": item.get("error_message", "Processing failed."),
            }
        )

    st.dataframe(failure_rows, use_container_width=True, hide_index=True)

    with st.expander("ℹ️ Common Document Remediation Guidance", expanded=False):
        st.markdown(
            """
            - **Unsupported File Format**: Ensure files use standard `.pdf` or `.txt` extensions.
            - **Empty File (0 bytes)**: Verify file is not zero bytes or blank whitespace.
            - **Scanned or Image-only PDF**: Documents must contain searchable, selectable text (OCR is not supported in POC).
            - **Insufficient Text**: Resumes must contain at least 100 characters of extractable text content.
            - **Corrupt File**: Re-export or save the PDF from Word/Google Docs before uploading.
            """
        )
