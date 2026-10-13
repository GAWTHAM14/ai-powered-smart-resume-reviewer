"""Deep candidate evaluation inspector component.

Enforces refinements:
- Displays evidence-based evaluation, skills breakdown, strengths, gaps, and tailored questions.
- Relegates provider and prompt audit info to a collapsed 'Technical Audit Details' expander.
- Renders all model-generated strings safely without unsafe HTML, strictly escaping chips.
- Uses native bordered containers and tabs without decorative emojis.
"""

from typing import Any, Dict, List, Optional
import streamlit as st

from presentation.theme import render_badge, render_skill_chip


def render_candidate_detail(
    analyses: List[Dict[str, Any]],
    selected_resume_id: Optional[int],
) -> None:
    """Render the deep inspection panel for the selected candidate."""
    if not analyses:
        return

    # Find the target analysis
    target = None
    if selected_resume_id is not None:
        for a in analyses:
            if a.get("resume_id") == selected_resume_id:
                target = a
                break

    if target is None:
        target = analyses[0]

    file_name = target.get("file_name", "Unknown Document")
    match_pct = target.get("skill_match_percentage", 0)
    fit_cat = target.get("fit_category", "Unknown")

    st.markdown("---")
    st.markdown(f"### Candidate Evaluation: {file_name}")

    # Top KPI Metrics Row
    with st.container(border=True):
        m_col1, m_col2, m_col3 = st.columns([1, 1, 2])
        with m_col1:
            st.metric("Skill Match Score", f"{match_pct}%")
        with m_col2:
            st.metric("Fit Category", fit_cat)
        with m_col3:
            st.caption(f"Evaluated At: {target.get('completed_at', 'N/A')}")
            st.caption(f"Analysis ID: {target.get('analysis_id', 'N/A')}")
            st.caption(f"Resume ID: {target.get('resume_id', 'N/A')}")

    # Evaluation Justification
    with st.container(border=True):
        st.markdown("#### Evaluation Summary")
        justification_text = target.get("justification", "No justification provided.")
        st.write(justification_text)

    # Skills Assessment
    with st.container(border=True):
        st.markdown("#### Skills Assessment")
        sk_col1, sk_col2, sk_col3 = st.columns(3)

        with sk_col1:
            st.markdown("**Required Skills**")
            req = target.get("required_skills", [])
            if req:
                req_chips = "".join([render_skill_chip(s, "required") for s in req if s])
                st.markdown(f'<div style="line-height:2.4;">{req_chips}</div>', unsafe_allow_html=True)
            else:
                st.caption("No specific required skills extracted.")

        with sk_col2:
            st.markdown("**Matching Skills**")
            matching = target.get("matching_skills", [])
            if matching:
                mat_chips = "".join([render_skill_chip(s, "matching") for s in matching if s])
                st.markdown(f'<div style="line-height:2.4;">{mat_chips}</div>', unsafe_allow_html=True)
            else:
                st.caption("No matching skills detected.")

        with sk_col3:
            st.markdown("**Missing Skills**")
            missing = target.get("missing_skills", [])
            if missing:
                mis_chips = "".join([render_skill_chip(s, "missing") for s in missing if s])
                st.markdown(f'<div style="line-height:2.4;">{mis_chips}</div>', unsafe_allow_html=True)
            else:
                st.caption("None (All required skills evidenced).")

    # Qualitative Assessment (Strengths & Improvement Areas)
    with st.container(border=True):
        st.markdown("#### Qualitative Assessment")
        qual_col1, qual_col2 = st.columns(2)

        with qual_col1:
            st.markdown("**Key Candidate Strengths**")
            strengths = target.get("strengths", [])
            if strengths:
                for item in strengths:
                    st.write(f"- {item}")
            else:
                st.caption("No explicit strengths highlighted.")

        with qual_col2:
            st.markdown("**Candidate Development Areas**")
            gaps = target.get("improvement_areas", [])
            if gaps:
                for item in gaps:
                    st.write(f"- {item}")
            else:
                st.caption("No explicit gaps flagged.")

    # Tailored Interview Guide (Tabs)
    with st.container(border=True):
        st.markdown("#### Tailored Interview Guide")
        tab_tech, tab_behav = st.tabs(["Technical Questions", "Behavioural Questions"])

        with tab_tech:
            tech_questions = target.get("technical_questions", [])
            if tech_questions:
                for idx, q in enumerate(tech_questions, start=1):
                    st.markdown(f"**Question {idx}:** {q}")
            else:
                st.caption("No technical questions generated.")

        with tab_behav:
            behav_questions = target.get("behavioural_questions", [])
            if behav_questions:
                for idx, q in enumerate(behav_questions, start=1):
                    st.markdown(f"**Question {idx}:** {q}")
            else:
                st.caption("No behavioural questions generated.")

    # Warnings (if any)
    warnings = target.get("warnings", [])
    if warnings:
        for w in warnings:
            st.warning(f"Note: {w}")

    # Technical Audit Details (Collapsed)
    with st.expander("Technical Audit Details (Internal)", expanded=False):
        provider_name = target.get("provider_name", "unknown")
        st.caption(f"Provider Backend: {provider_name}")
        st.caption(f"Model: {target.get('model_name', 'N/A')}")
        st.caption(f"Prompt Version: {target.get('prompt_version', 'N/A')}")
        st.caption(f"LLM Semantic Percentage: {target.get('llm_skill_match_percentage', 'N/A')}%")
        st.caption(f"Analysis ID: {target.get('analysis_id', 'N/A')}")
        st.caption(f"Resume ID: {target.get('resume_id', 'N/A')}")
        st.caption(f"Required Skills List: {', '.join(target.get('required_skills', []))}")
        if provider_name == "mock":
            st.warning(
                "Mock AI mode is active. Results are predefined synthetic outputs and do not "
                "represent an actual comparison of the uploaded resume and Job Description."
            )
