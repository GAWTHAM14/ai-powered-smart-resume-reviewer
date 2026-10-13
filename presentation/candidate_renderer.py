"""Deep candidate evaluation inspector component.

Enforces refinements 11 and 12:
- Displays evidence-based evaluation, skills breakdown, strengths, gaps, and tailored questions.
- Relegates provider and prompt audit info to a collapsed 'Technical Audit Details' expander.
- Renders all model-generated strings safely without unsafe HTML.
"""

from typing import Any, Dict, List, Optional
import streamlit as st


def render_candidate_detail(
    analyses: List[Dict[str, Any]],
    selected_resume_id: Optional[int],
) -> None:
    """Render the deep inspection card for the selected candidate."""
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

    st.markdown("---")
    st.markdown(f"### 🔎 Detailed Evaluation: **{target.get('file_name')}**")

    # Header metric indicators
    score_col, fit_col, time_col = st.columns([1, 1, 2])
    with score_col:
        st.metric("Skill Match Score", f"{target.get('skill_match_percentage')}%")
    with fit_col:
        st.metric("Fit Category", target.get("fit_category"))
    with time_col:
        st.caption(f"Evaluated At: {target.get('completed_at')}")
        st.caption(f"Analysis ID: {target.get('analysis_id')}")

    # Justification Card
    st.markdown("#### 📝 Evaluation Justification")
    justification_text = target.get("justification", "No justification provided.")
    st.info(justification_text)

    # Skills Breakdown
    st.markdown("#### 🛠️ Skills Breakdown")
    skill_col1, skill_col2 = st.columns(2)

    with skill_col1:
        st.markdown("**Matching Skills (Evidenced in Resume)**")
        matching = target.get("matching_skills", [])
        if matching:
            for s in matching:
                st.write(f"- ✅ {s}")
        else:
            st.caption("No matching skills detected.")

    with skill_col2:
        st.markdown("**Missing Skills (Required by JD)**")
        missing = target.get("missing_skills", [])
        if missing:
            for s in missing:
                st.write(f"- ❌ {s}")
        else:
            st.caption("None (All required skills evidenced).")

    # Qualitative Strengths & Improvement Areas
    st.markdown("#### 💡 Qualitative Assessment")
    qual_col1, qual_col2 = st.columns(2)

    with qual_col1:
        st.markdown("**Key Candidate Strengths**")
        strengths = target.get("strengths", [])
        if strengths:
            for item in strengths:
                st.write(f"• {item}")
        else:
            st.caption("No explicit strengths highlighted.")

    with qual_col2:
        st.markdown("**Candidate Development / Gap Areas**")
        gaps = target.get("improvement_areas", [])
        if gaps:
            for item in gaps:
                st.write(f"• {item}")
        else:
            st.caption("No explicit gaps flagged.")

    # Tailored Interview Questions
    st.markdown("#### 🎯 Tailored Interview Questions")

    tech_questions = target.get("technical_questions", [])
    with st.expander(f"💻 Technical Questions ({len(tech_questions)} questions)", expanded=True):
        if tech_questions:
            for idx, q in enumerate(tech_questions, start=1):
                st.write(f"**Q{idx}.** {q}")
        else:
            st.caption("No technical questions generated.")

    behav_questions = target.get("behavioural_questions", [])
    with st.expander(f"🤝 Behavioural Questions ({len(behav_questions)} questions)", expanded=True):
        if behav_questions:
            for idx, q in enumerate(behav_questions, start=1):
                st.write(f"**Q{idx}.** {q}")
        else:
            st.caption("No behavioural questions generated.")

    # Warnings (if any)
    warnings = target.get("warnings", [])
    if warnings:
        st.markdown("#### ⚠️ Ambiguity & Model Warnings")
        for w in warnings:
            st.warning(f"Note: {w}")

    # Refinement 11: Collapsed technical audit expander
    with st.expander("⚙️ Technical Audit Details (Internal)", expanded=False):
        provider_name = target.get("provider_name", "unknown")
        st.caption(f"Provider Backend: {provider_name}")
        st.caption(f"Model: {target.get('model_name')}")
        st.caption(f"Prompt Version: {target.get('prompt_version')}")
        st.caption(f"LLM Semantic Percentage: {target.get('llm_skill_match_percentage')}%")
        st.caption(f"Required Skills List: {', '.join(target.get('required_skills', []))}")
        if provider_name == "mock":
            st.warning(
                "⚠️ Mock AI mode is active. Results are predefined synthetic outputs and do not "
                "represent an actual comparison of the uploaded resume and Job Description."
            )
