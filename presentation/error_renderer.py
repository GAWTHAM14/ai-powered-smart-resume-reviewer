"""Renderer for failed / incomplete resume document auditing.

Enforces refinements:
- Displays failed resumes separately from completed candidate analyses under 'Files Requiring Attention'.
- Never labels a failure as 'Poor Match', '0% Match', or 'Candidate Rejection'.
- Shows only file name, safe processing stage, safe status, and user-facing remediation advice.
- Completely avoids stack traces, database internals, and raw document contents.
- Uses native container styling without decorative emojis.
"""

from typing import Any, Dict, List
import streamlit as st


def render_error_panel(failed_resumes: List[Dict[str, Any]]) -> None:
    """Render the audit table for failed or incomplete resume documents."""
    if not failed_resumes:
        return

    st.markdown("---")
    with st.container(border=True):
        st.markdown("### Files Requiring Attention")
        st.caption(
            "The following files could not be evaluated due to document validation, extraction, or processing issues. "
            "These items are isolated and not included in candidate scoring or fit assessments."
        )

        failure_rows = []
        for item in failed_resumes:
            failure_rows.append(
                {
                    "File Name": item.get("file_name", "Unknown"),
                    "Processing Stage": item.get("error_stage", "UNKNOWN"),
                    "Status": item.get("extraction_status") or item.get("analysis_status"),
                    "Remediation Advice": item.get("error_message", "Processing failed."),
                }
            )

        st.dataframe(failure_rows, use_container_width=True, hide_index=True)

        with st.expander("Common Document Remediation Guidance", expanded=False):
            st.markdown(
                """
                - **Unsupported File Format**: Ensure files use standard `.pdf` or `.txt` extensions.
                - **Empty File (0 bytes)**: Verify the file contains text content and is not empty.
                - **Scanned or Image-only PDF**: Documents must contain searchable, selectable text (OCR is not supported in POC).
                - **Insufficient Text**: Resumes must contain at least 100 characters of extractable text content.
                - **Corrupt File**: Re-export or save the PDF from Word or Google Docs before uploading.
                """
            )
