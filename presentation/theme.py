"""Centralized UI theme, design tokens, safe SVG icons, and HTML presentation helpers.

Strictly preserves architectural boundaries:
- Pure presentation styling and layout helpers.
- Never mutates business models, services, or persistence layers.
- Strict unsafe_allow_html boundary: only developer-authored CSS, fixed SVGs,
  and explicitly escaped (html.escape) presentation strings.
"""

import html
from typing import Dict, Optional
import streamlit as st

# ---------------------------------------------------------------------------
# Design Tokens
# ---------------------------------------------------------------------------

DESIGN_TOKENS: Dict[str, str] = {
    # Sidebar Palette (Dark Charcoal)
    "sidebar_bg": "#1F2429",
    "sidebar_card": "#252B31",
    "sidebar_border": "#2E363F",
    "sidebar_text": "#F3F4F6",
    "sidebar_text_muted": "#94A3B8",
    # Main Workspace Palette (Light Neutral)
    "main_bg": "#F5F7F9",
    "card_bg": "#FFFFFF",
    "card_border": "#E2E7EC",
    "card_border_subtle": "#EDF2F7",
    "text_primary": "#20242A",
    "text_secondary": "#4B5563",
    "text_muted": "#6B7280",
    # Brand Accent Palette (Emerald / Teal)
    "primary_accent": "#18B979",
    "primary_hover": "#129B65",
    "primary_dark": "#0F7F55",
    "primary_light": "#EBF8F2",
    # Semantic Feedback Palette
    "success_text": "#0F6B44",
    "success_bg": "#EBF8F2",
    "success_border": "#A3E6CB",
    "warning_text": "#945700",
    "warning_bg": "#FEF7EC",
    "warning_border": "#F8D8A0",
    "error_text": "#9E2A32",
    "error_bg": "#FDF2F3",
    "error_border": "#F7B2B7",
    "info_text": "#1D5290",
    "info_bg": "#F0F6FC",
    "info_border": "#B4D5FE",
    "neutral_text": "#374151",
    "neutral_bg": "#F3F4F6",
    "neutral_border": "#D1D5DB",
}

# ---------------------------------------------------------------------------
# Fixed Developer-Authored Monochrome SVG Icons (16x16, currentColor)
# ---------------------------------------------------------------------------

_SVG_ICONS: Dict[str, str] = {
    "document": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>'
        '<polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line>'
        '<line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>'
    ),
    "history": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>'
    ),
    "plus": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>'
    ),
    "trash": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4'
        'a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>'
    ),
    "check": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<polyline points="20 6 9 17 4 12"></polyline></svg>'
    ),
    "alert": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path>'
        '<line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>'
    ),
    "info": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line>'
        '<line x1="12" y1="8" x2="12.01" y2="8"></line></svg>'
    ),
    "shield": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path></svg>'
    ),
    "download": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>'
        '<polyline points="7 10 12 15 17 10"></polyline><line x1="12" y1="15" x2="12" y2="3"></line></svg>'
    ),
    "briefcase": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<rect x="2" y="7" width="20" height="14" rx="2" ry="2"></rect>'
        '<path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"></path></svg>'
    ),
    "user": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>'
        '<circle cx="12" cy="7" r="4"></circle></svg>'
    ),
}


def get_svg_icon(name: str) -> str:
    """Return fixed developer-owned inline SVG icon markup."""
    return _SVG_ICONS.get(name, "")


# ---------------------------------------------------------------------------
# Global CSS Injector
# ---------------------------------------------------------------------------

_GLOBAL_CSS = f"""
<style>
/* -------------------------------------------------------------------------
   Global Typography & Layout Structure
   ------------------------------------------------------------------------- */
html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {{
    font-family: Inter, "Segoe UI", Roboto, Helvetica, Arial, sans-serif !important;
    background-color: {DESIGN_TOKENS['main_bg']} !important;
    color: {DESIGN_TOKENS['text_primary']} !important;
}}

/* Main Workspace Constraint */
[data-testid="stMainBlockContainer"] {{
    max-width: 1360px !important;
    padding-top: 2rem !important;
    padding-bottom: 4rem !important;
    padding-left: 2rem !important;
    padding-right: 2rem !important;
}}

/* Header Typography Hierarchy */
h1, [data-testid="stHeading"] h1 {{
    font-size: 28px !important;
    font-weight: 700 !important;
    color: {DESIGN_TOKENS['text_primary']} !important;
    letter-spacing: -0.02em !important;
    margin-bottom: 0.25rem !important;
}}

h2, [data-testid="stHeading"] h2 {{
    font-size: 22px !important;
    font-weight: 700 !important;
    color: {DESIGN_TOKENS['text_primary']} !important;
    letter-spacing: -0.01em !important;
}}

h3, [data-testid="stHeading"] h3 {{
    font-size: 18px !important;
    font-weight: 600 !important;
    color: {DESIGN_TOKENS['text_primary']} !important;
    letter-spacing: -0.01em !important;
}}

h4, [data-testid="stHeading"] h4 {{
    font-size: 15px !important;
    font-weight: 600 !important;
    color: {DESIGN_TOKENS['text_primary']} !important;
}}

p, span, label, div {{
    font-size: 14px;
    line-height: 1.5;
}}

/* -------------------------------------------------------------------------
   Sidebar Architecture (Dark Charcoal)
   ------------------------------------------------------------------------- */
[data-testid="stSidebar"] {{
    background-color: {DESIGN_TOKENS['sidebar_bg']} !important;
    border-right: 1px solid {DESIGN_TOKENS['sidebar_border']} !important;
}}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] span,
[data-testid="stSidebar"] label {{
    color: {DESIGN_TOKENS['sidebar_text']} !important;
}}

[data-testid="stSidebar"] hr {{
    border-color: {DESIGN_TOKENS['sidebar_border']} !important;
    margin: 1.25rem 0 !important;
}}

/* Sidebar Radio Navigation Rows */
[data-testid="stSidebar"] [data-testid="stRadio"] {{
    background: transparent !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] [data-testid="stWidgetLabel"] {{
    display: none !important;
}}

[data-testid="stSidebar"] [data-testid="stRadioGroup"] label {{
    background: {DESIGN_TOKENS['sidebar_card']} !important;
    border: 1px solid {DESIGN_TOKENS['sidebar_border']} !important;
    border-radius: 6px !important;
    padding: 8px 12px !important;
    margin-bottom: 6px !important;
    display: flex !important;
    align-items: center !important;
    transition: all 0.15s ease-in-out !important;
    cursor: pointer !important;
}}

[data-testid="stSidebar"] [data-testid="stRadioGroup"] label p,
[data-testid="stSidebar"] [data-testid="stRadioGroup"] label span,
[data-testid="stSidebar"] [data-testid="stRadioGroup"] label div {{
    color: {DESIGN_TOKENS['sidebar_text']} !important;
    font-size: 13px !important;
    font-weight: 500 !important;
}}

[data-testid="stSidebar"] [data-testid="stRadioGroup"] label:hover {{
    border-color: {DESIGN_TOKENS['primary_accent']} !important;
    background: #2D343C !important;
}}

/* Sidebar Selectbox */
[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
    background-color: {DESIGN_TOKENS['sidebar_card']} !important;
    border: 1px solid {DESIGN_TOKENS['sidebar_border']} !important;
    color: {DESIGN_TOKENS['sidebar_text']} !important;
    border-radius: 6px !important;
}}

[data-testid="stSidebar"] div[data-baseweb="select"] * {{
    color: {DESIGN_TOKENS['sidebar_text']} !important;
}}

/* Sidebar Buttons */
[data-testid="stSidebar"] button {{
    background-color: {DESIGN_TOKENS['sidebar_card']} !important;
    border: 1px solid {DESIGN_TOKENS['sidebar_border']} !important;
    border-radius: 6px !important;
    color: {DESIGN_TOKENS['sidebar_text']} !important;
}}

[data-testid="stSidebar"] button * {{
    color: {DESIGN_TOKENS['sidebar_text']} !important;
}}

[data-testid="stSidebar"] button:hover {{
    background-color: #2D343C !important;
    border-color: {DESIGN_TOKENS['primary_accent']} !important;
    color: {DESIGN_TOKENS['primary_accent']} !important;
}}

[data-testid="stSidebar"] button:hover * {{
    color: {DESIGN_TOKENS['primary_accent']} !important;
}}

/* Sidebar Danger Buttons (Confirm Delete) */
[data-testid="stSidebar"] button[kind="primary"] {{
    background-color: {DESIGN_TOKENS['error_text']} !important;
    border-color: #781E24 !important;
    color: #FFFFFF !important;
}}

[data-testid="stSidebar"] button[kind="primary"] * {{
    color: #FFFFFF !important;
}}

[data-testid="stSidebar"] button[kind="primary"]:hover {{
    background-color: #781E24 !important;
}}

/* Sidebar Collapse Control: Ensure high contrast visibility */
[data-testid="stSidebarCollapseButton"] button,
[data-testid="collapsedControl"] button {{
    color: {DESIGN_TOKENS['sidebar_text']} !important;
    background-color: transparent !important;
}}

/* -------------------------------------------------------------------------
   Native Bordered Containers (Cards)
   ------------------------------------------------------------------------- */
[data-testid="stVerticalBlockBorderWrapper"] {{
    background-color: {DESIGN_TOKENS['card_bg']} !important;
    border: 1px solid {DESIGN_TOKENS['card_border']} !important;
    border-radius: 8px !important;
    padding: 1.25rem !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04) !important;
    margin-bottom: 1.25rem !important;
}}

/* -------------------------------------------------------------------------
   Button Styling & Contrast Hierarchy
   ------------------------------------------------------------------------- */
button {{
    border-radius: 6px !important;
    font-size: 14px !important;
    font-weight: 500 !important;
    padding: 6px 16px !important;
    min-height: 38px !important;
    transition: all 0.15s ease-in-out !important;
}}

/* Main Workspace Primary Buttons */
[data-testid="stMain"] button[kind="primary"],
[data-testid="stMain"] [data-testid="stFormSubmitButton"] > button,
[data-testid="stMain"] .stDownloadButton > button {{
    background-color: {DESIGN_TOKENS['primary_accent']} !important;
    color: #FFFFFF !important;
    border: 1px solid {DESIGN_TOKENS['primary_dark']} !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06) !important;
}}

[data-testid="stMain"] button[kind="primary"] *,
[data-testid="stMain"] [data-testid="stFormSubmitButton"] > button *,
[data-testid="stMain"] .stDownloadButton > button * {{
    color: #FFFFFF !important;
    font-weight: 600 !important;
}}

[data-testid="stMain"] button[kind="primary"]:hover,
[data-testid="stMain"] [data-testid="stFormSubmitButton"] > button:hover,
[data-testid="stMain"] .stDownloadButton > button:hover {{
    background-color: {DESIGN_TOKENS['primary_hover']} !important;
    border-color: {DESIGN_TOKENS['primary_dark']} !important;
}}

/* Main Workspace Secondary Buttons */
[data-testid="stMain"] button[kind="secondary"] {{
    background-color: {DESIGN_TOKENS['card_bg']} !important;
    color: {DESIGN_TOKENS['text_primary']} !important;
    border: 1px solid {DESIGN_TOKENS['card_border']} !important;
}}

[data-testid="stMain"] button[kind="secondary"] * {{
    color: {DESIGN_TOKENS['text_primary']} !important;
    font-weight: 500 !important;
}}

[data-testid="stMain"] button[kind="secondary"]:hover {{
    background-color: #F9FAFB !important;
    border-color: #D1D5DB !important;
}}

/* -------------------------------------------------------------------------
   Form Controls (Text Inputs, Areas, Selects)
   ------------------------------------------------------------------------- */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea {{
    background-color: {DESIGN_TOKENS['card_bg']} !important;
    border: 1px solid {DESIGN_TOKENS['card_border']} !important;
    border-radius: 6px !important;
    color: {DESIGN_TOKENS['text_primary']} !important;
    font-size: 14px !important;
}}

[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {{
    border-color: {DESIGN_TOKENS['primary_accent']} !important;
    box-shadow: 0 0 0 2px rgba(24, 185, 121, 0.2) !important;
}}

/* Main Workspace Selectboxes */
[data-testid="stMain"] div[data-baseweb="select"] > div {{
    background-color: #FFFFFF !important;
    border: 1px solid {DESIGN_TOKENS['card_border']} !important;
    border-radius: 6px !important;
}}

[data-testid="stMain"] div[data-baseweb="select"] * {{
    color: {DESIGN_TOKENS['text_primary']} !important;
}}

/* -------------------------------------------------------------------------
   Summary Metric Cards
   ------------------------------------------------------------------------- */
[data-testid="stMetric"] {{
    background-color: {DESIGN_TOKENS['card_bg']} !important;
    border: 1px solid {DESIGN_TOKENS['card_border']} !important;
    border-radius: 6px !important;
    padding: 12px 16px !important;
}}

[data-testid="stMetricLabel"] p {{
    font-size: 12px !important;
    text-transform: uppercase !important;
    font-weight: 600 !important;
    letter-spacing: 0.04em !important;
    color: {DESIGN_TOKENS['text_secondary']} !important;
}}

[data-testid="stMetricValue"] div {{
    font-size: 22px !important;
    font-weight: 700 !important;
    color: {DESIGN_TOKENS['text_primary']} !important;
}}

/* -------------------------------------------------------------------------
   Dataframe Table Styling
   ------------------------------------------------------------------------- */
[data-testid="stDataFrame"] {{
    border: 1px solid {DESIGN_TOKENS['card_border']} !important;
    border-radius: 6px !important;
    overflow: hidden !important;
}}

/* -------------------------------------------------------------------------
   Tabs & Expanders
   ------------------------------------------------------------------------- */
[data-testid="stTabs"] button[aria-selected="true"] {{
    color: {DESIGN_TOKENS['primary_dark']} !important;
    border-bottom-color: {DESIGN_TOKENS['primary_accent']} !important;
    font-weight: 600 !important;
}}

[data-testid="stExpander"] {{
    border: 1px solid {DESIGN_TOKENS['card_border']} !important;
    border-radius: 6px !important;
    background-color: {DESIGN_TOKENS['card_bg']} !important;
    margin-bottom: 0.75rem !important;
}}

/* -------------------------------------------------------------------------
   Custom Presentation Components (Badges & Chips)
   ------------------------------------------------------------------------- */
.badge-pill {{
    display: inline-flex;
    align-items: center;
    padding: 3px 10px;
    border-radius: 9999px;
    font-size: 12px;
    font-weight: 600;
    line-height: 1.2;
    border: 1px solid transparent;
}}

.badge-good {{
    background-color: {DESIGN_TOKENS['success_bg']};
    color: {DESIGN_TOKENS['success_text']};
    border-color: {DESIGN_TOKENS['success_border']};
}}

.badge-average {{
    background-color: {DESIGN_TOKENS['warning_bg']};
    color: {DESIGN_TOKENS['warning_text']};
    border-color: {DESIGN_TOKENS['warning_border']};
}}

.badge-poor {{
    background-color: {DESIGN_TOKENS['error_bg']};
    color: {DESIGN_TOKENS['error_text']};
    border-color: {DESIGN_TOKENS['error_border']};
}}

.badge-info {{
    background-color: {DESIGN_TOKENS['info_bg']};
    color: {DESIGN_TOKENS['info_text']};
    border-color: {DESIGN_TOKENS['info_border']};
}}

.badge-neutral {{
    background-color: {DESIGN_TOKENS['neutral_bg']};
    color: {DESIGN_TOKENS['neutral_text']};
    border-color: {DESIGN_TOKENS['neutral_border']};
}}

.sidebar-job-card .badge-good {{
    background-color: rgba(24, 185, 121, 0.15) !important;
    color: #34D399 !important;
    border-color: rgba(24, 185, 121, 0.3) !important;
}}

.sidebar-job-card .badge-average {{
    background-color: rgba(193, 123, 16, 0.15) !important;
    color: #FBBF24 !important;
    border-color: rgba(193, 123, 16, 0.3) !important;
}}

.sidebar-job-card .badge-poor {{
    background-color: rgba(194, 65, 75, 0.15) !important;
    color: #F87171 !important;
    border-color: rgba(194, 65, 75, 0.3) !important;
}}

.skill-chip {{
    display: inline-block;
    padding: 4px 10px;
    margin: 3px 4px 3px 0;
    border-radius: 4px;
    font-size: 12px;
    font-weight: 500;
    word-break: break-word;
    border: 1px solid transparent;
}}

.skill-chip-required {{
    background-color: {DESIGN_TOKENS['neutral_bg']};
    color: {DESIGN_TOKENS['neutral_text']};
    border-color: {DESIGN_TOKENS['neutral_border']};
}}

.skill-chip-matching {{
    background-color: {DESIGN_TOKENS['success_bg']};
    color: {DESIGN_TOKENS['success_text']};
    border-color: {DESIGN_TOKENS['success_border']};
}}

.skill-chip-missing {{
    background-color: {DESIGN_TOKENS['error_bg']};
    color: {DESIGN_TOKENS['error_text']};
    border-color: {DESIGN_TOKENS['error_border']};
}}

.sidebar-job-card {{
    background-color: {DESIGN_TOKENS['sidebar_card']};
    border: 1px solid {DESIGN_TOKENS['sidebar_border']};
    border-radius: 6px;
    padding: 12px;
    margin-top: 10px;
    margin-bottom: 12px;
}}

.sidebar-job-title {{
    color: {DESIGN_TOKENS['sidebar_text']};
    font-size: 13px;
    font-weight: 600;
    margin-bottom: 4px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}

.sidebar-job-meta {{
    color: {DESIGN_TOKENS['sidebar_text_muted']};
    font-size: 11px;
    margin-bottom: 2px;
}}

.responsible-use-card {{
    background-color: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-left: 4px solid {DESIGN_TOKENS['primary_accent']};
    border-radius: 6px;
    padding: 12px 16px;
    margin: 12px 0 20px 0;
}}
</style>
"""


def apply_theme() -> None:
    """Inject centralized global stylesheet into Streamlit."""
    st.markdown(_GLOBAL_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Safe HTML Presentation Helpers
# ---------------------------------------------------------------------------


def render_badge(label: str, variant: Optional[str] = None) -> str:
    """Render an HTML pill badge with strictly escaped label text.

    If variant is not specified, it is inferred from the label string.
    Variants: 'good', 'average', 'poor', 'info', 'neutral'.
    """
    safe_label = html.escape(str(label).strip())

    if variant is None:
        lower = safe_label.lower()
        if "good" in lower or "completed" in lower:
            v = "good"
        elif "average" in lower or "partially" in lower:
            v = "average"
        elif "poor" in lower or "failed" in lower or "incomplete" in lower:
            v = "poor"
        elif "created" in lower or "processing" in lower:
            v = "info"
        else:
            v = "neutral"
    else:
        v = variant.lower()

    return f'<span class="badge-pill badge-{v}">{safe_label}</span>'


def render_skill_chip(skill: str, variant: str) -> str:
    """Render a skill tag chip with strictly escaped skill name.

    Variants: 'required', 'matching', 'missing'.
    """
    safe_skill = html.escape(str(skill).strip())
    if not safe_skill:
        return ""

    v = variant.lower() if variant in ("required", "matching", "missing") else "required"
    return f'<span class="skill-chip skill-chip-{v}">{safe_skill}</span>'


def render_responsible_use_panel() -> None:
    """Render the standard responsible-use information panel."""
    icon_svg = get_svg_icon("shield")
    panel_html = (
        f'<div class="responsible-use-card">'
        f'<div style="display:flex; align-items:center; gap:8px; font-weight:600; font-size:13px; color:{DESIGN_TOKENS["text_primary"]}; margin-bottom:4px;">'
        f'{icon_svg} <span>Responsible use</span>'
        f'</div>'
        f'<div style="font-size:12.5px; color:{DESIGN_TOKENS["text_secondary"]}; line-height:1.45;">'
        f'This application provides AI-assisted screening insights. Final hiring, shortlisting, and rejection '
        f'decisions require human review. Skill-match percentages and fit categories must not be used as the sole basis '
        f'for an employment decision.'
        f'</div>'
        f'</div>'
    )
    st.markdown(panel_html, unsafe_allow_html=True)
