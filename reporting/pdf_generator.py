"""ReportLab Platypus PDF report generator.

Enforces refinements 1, 3, 4, 5, 6, 7, and 8:
- Centralized safe XML/HTML escaping for all dynamic strings.
- Robust two-pass NumberedCanvas for accurate 'Page X of Y' footers.
- In-memory io.BytesIO rendering returning validated ReportOutput.
- Professional A4 styling with restrained corporate color palette.
- Clear review order labeling without rank numbers.
"""

from datetime import datetime, timezone
import io
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from reporting.exceptions import PDFGenerationError
from reporting.models import CandidateReportItem, ReportInput, ReportOutput


# ---------------------------------------------------------------------------
# Centralized Safe Text Helper (Refinement 1)
# ---------------------------------------------------------------------------

def safe_text(value: str | None) -> str:
    """Escape special XML entities (<, >, &) to prevent ReportLab paragraph parse errors."""
    if value is None:
        return ""
    text_str = str(value)
    return xml_escape(text_str, entities={'"': "&quot;", "'": "&apos;"})


# ---------------------------------------------------------------------------
# Two-Pass Numbered Canvas for Accurate Page X of Y (Refinement 5)
# ---------------------------------------------------------------------------

class NumberedCanvas(canvas.Canvas):
    """Custom canvas that records page objects on pass 1 and draws footers on pass 2."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count: int) -> None:
        """Draw running header and running footer with exact total page count."""
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))  # Slate gray

        # Running Header (pages > 1)
        if self._pageNumber > 1:
            self.drawString(40, 805, "AI-Powered Smart Resume Reviewer — Evaluation Report")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(40, 800, 555, 800)

        # Running Footer
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(555, 25, page_str)
        self.drawString(40, 25, "Confidential — Internal Human-in-the-Loop Review Only")

        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(40, 35, 555, 35)

        self.restoreState()


# ---------------------------------------------------------------------------
# PDF Report Generator
# ---------------------------------------------------------------------------

class PdfReportGenerator:
    """Generates professional evaluation reports in memory using ReportLab Platypus."""

    def __init__(self) -> None:
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self) -> None:
        """Define consistent corporate typography and color tokens."""
        # Main Title
        self.title_style = ParagraphStyle(
            "DocTitle",
            parent=self.styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#0F172A"),  # Deep navy
            spaceAfter=4,
        )

        # Section Heading
        self.heading2_style = ParagraphStyle(
            "DocHeading2",
            parent=self.styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#1E3A8A"),  # Royal navy
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        )

        # Subsection Heading
        self.heading3_style = ParagraphStyle(
            "DocHeading3",
            parent=self.styles["Heading3"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#334155"),
            spaceBefore=6,
            spaceAfter=2,
            keepWithNext=True,
        )

        # Body text
        self.body_style = ParagraphStyle(
            "DocBody",
            parent=self.styles["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#334155"),
            spaceAfter=4,
        )

        # Notice Callout Style
        self.notice_style = ParagraphStyle(
            "DocNotice",
            parent=self.styles["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#1E293B"),
        )

        # Table cell style
        self.cell_style = ParagraphStyle(
            "DocCell",
            parent=self.styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#1E293B"),
        )

        self.cell_header_style = ParagraphStyle(
            "DocCellHeader",
            parent=self.styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#FFFFFF"),
        )

    def generate(self, report_input: ReportInput) -> ReportOutput:
        """Render ReportInput into binary ReportOutput using ReportLab Platypus."""
        try:
            buffer = io.BytesIO()

            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                leftMargin=40,
                rightMargin=40,
                topMargin=50,
                bottomMargin=45,
            )

            story = []

            # 1. Document Title & Header
            story.append(Paragraph("AI-Powered Smart Resume Reviewer", self.title_style))
            subtitle = f"Candidate Evaluation Report — Job #{report_input.job_id}: {safe_text(report_input.display_job_title)}"
            story.append(Paragraph(subtitle, self.heading2_style))
            story.append(Spacer(1, 6))

            # 2. Responsible-Use Notice (Refinement 7.2)
            notice_text = (
                "<b>RESPONSIBLE-USE NOTICE</b>: This report contains AI-assisted screening insights. "
                "Final hiring, shortlisting, and rejection decisions require human review. "
                "Skill-match percentages and fit categories must not be used as the sole basis for an employment decision."
            )
            notice_table = Table(
                [[Paragraph(notice_text, self.notice_style)]],
                colWidths=[515],
            )
            notice_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#CBD5E1")),
                        ("PADDING", (0, 0), (-1, -1), 8),
                    ]
                )
            )
            story.append(notice_table)

            # If any candidate was evaluated using mock provider, display mock notice (Requirement 5.B)
            has_mock = any(c.provider_name == "mock" for c in report_input.candidates)
            if has_mock:
                mock_text = (
                    "<b>MOCK AI MODE ACTIVE</b>: Results are predefined synthetic outputs "
                    "and do not represent an actual comparison of the uploaded resume and Job Description."
                )
                mock_table = Table(
                    [[Paragraph(mock_text, self.notice_style)]],
                    colWidths=[515],
                )
                mock_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#F59E0B")),
                            ("PADDING", (0, 0), (-1, -1), 6),
                        ]
                    )
                )
                story.append(Spacer(1, 4))
                story.append(mock_table)

            story.append(Spacer(1, 10))

            # 3. Job Metadata Overview
            metadata_rows = [
                [
                    Paragraph("<b>Job Identifier:</b>", self.cell_style),
                    Paragraph(f"#{report_input.job_id}", self.cell_style),
                    Paragraph("<b>Status:</b>", self.cell_style),
                    Paragraph(safe_text(report_input.job_status), self.cell_style),
                ],
                [
                    Paragraph("<b>Job Title:</b>", self.cell_style),
                    Paragraph(safe_text(report_input.display_job_title), self.cell_style),
                    Paragraph("<b>Generated:</b>", self.cell_style),
                    Paragraph(safe_text(report_input.report_generated_at[:19]), self.cell_style),
                ],
                [
                    Paragraph("<b>Evaluated Candidates:</b>", self.cell_style),
                    Paragraph(str(len(report_input.candidates)), self.cell_style),
                    Paragraph("<b>Unevaluated Files:</b>", self.cell_style),
                    Paragraph(str(len(report_input.failed_resumes)), self.cell_style),
                ],
            ]
            meta_table = Table(metadata_rows, colWidths=[120, 140, 100, 155])
            meta_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(meta_table)
            story.append(Spacer(1, 12))

            # 4. Job Description Section
            story.append(Paragraph("Job Description", self.heading2_style))
            jd_p = Paragraph(safe_text(report_input.job_description), self.body_style)
            story.append(jd_p)
            story.append(Spacer(1, 14))

            # 5. Candidate Comparison Summary Table (Refinement 7)
            story.append(Paragraph("Candidate Comparison Summary", self.heading2_style))
            story.append(
                Paragraph(
                    "<i>Review order: Skill-match percentage, highest to lowest</i>",
                    self.body_style,
                )
            )

            # Sort candidates descending by calculated skill match percentage
            sorted_candidates = sorted(
                report_input.candidates,
                key=lambda c: c.calculated_skill_match_percentage,
                reverse=True,
            )

            table_data = [
                [
                    Paragraph("<b>Candidate File Name</b>", self.cell_header_style),
                    Paragraph("<b>Match %</b>", self.cell_header_style),
                    Paragraph("<b>Fit Category</b>", self.cell_header_style),
                    Paragraph("<b>Matched</b>", self.cell_header_style),
                    Paragraph("<b>Missing</b>", self.cell_header_style),
                ]
            ]
            for c in sorted_candidates:
                table_data.append(
                    [
                        Paragraph(safe_text(c.file_name), self.cell_style),
                        Paragraph(f"{c.calculated_skill_match_percentage}%", self.cell_style),
                        Paragraph(safe_text(c.fit_category), self.cell_style),
                        Paragraph(str(len(c.matching_skills)), self.cell_style),
                        Paragraph(str(len(c.missing_skills)), self.cell_style),
                    ]
                )

            summary_table = Table(table_data, colWidths=[205, 65, 115, 65, 65])
            summary_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                        ("ALIGN", (1, 1), (-1, -1), "CENTER"),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(summary_table)
            story.append(Spacer(1, 15))

            # 6. Detailed Individual Candidate Analyses (PageBreak per candidate)
            for candidate in sorted_candidates:
                story.append(PageBreak())
                self._build_candidate_section(story, candidate)

            # 7. Failed Resumes Summary (if any) (Refinement 2)
            if report_input.failed_resumes:
                story.append(PageBreak())
                self._build_failed_resumes_section(story, report_input.failed_resumes)

            # Build Document with NumberedCanvas
            doc.build(story, canvasmaker=NumberedCanvas)
            pdf_bytes = buffer.getvalue()

            # Refinement 4: Safe filename pattern
            safe_filename = f"resume_review_report_job_{report_input.job_id}.pdf"
            now_iso = datetime.now(timezone.utc).isoformat()

            # Refinement 3: Return validated ReportOutput
            return ReportOutput(
                file_name=safe_filename,
                mime_type="application/pdf",
                content=pdf_bytes,
                byte_size=len(pdf_bytes),
                generated_at=now_iso,
            )

        except Exception as exc:
            raise PDFGenerationError(f"Failed to generate PDF report: {exc}", cause=exc)

    def _build_candidate_section(
        self,
        story: list,
        candidate: CandidateReportItem,
    ) -> None:
        """Render deep evaluation details for a single candidate."""
        header_text = (
            f"<b>Candidate:</b> {safe_text(candidate.file_name)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Score:</b> {candidate.calculated_skill_match_percentage}% &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Fit:</b> {safe_text(candidate.fit_category)}"
        )
        story.append(Paragraph(header_text, self.heading2_style))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1E3A8A"), spaceAfter=8))

        # Justification
        story.append(Paragraph("<b>Evaluation Justification</b>", self.heading3_style))
        story.append(Paragraph(safe_text(candidate.justification), self.body_style))
        story.append(Spacer(1, 6))

        # Skills Grid
        skills_data = [
            [
                Paragraph("<b>Matching Skills (Evidenced)</b>", self.cell_header_style),
                Paragraph("<b>Missing Skills (JD Gaps)</b>", self.cell_header_style),
            ],
            [
                Paragraph(
                    "<br/>".join([f"• {safe_text(s)}" for s in candidate.matching_skills])
                    if candidate.matching_skills
                    else "<i>None detected</i>",
                    self.cell_style,
                ),
                Paragraph(
                    "<br/>".join([f"• {safe_text(s)}" for s in candidate.missing_skills])
                    if candidate.missing_skills
                    else "<i>None (All satisfied)</i>",
                    self.cell_style,
                ),
            ],
        ]
        skills_table = Table(skills_data, colWidths=[255, 260])
        skills_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(skills_table)
        story.append(Spacer(1, 8))

        # Strengths & Improvement Areas
        qual_data = [
            [
                Paragraph("<b>Candidate Strengths</b>", self.cell_header_style),
                Paragraph("<b>Improvement / Gap Areas</b>", self.cell_header_style),
            ],
            [
                Paragraph(
                    "<br/>".join([f"• {safe_text(s)}" for s in candidate.strengths])
                    if candidate.strengths
                    else "<i>None highlighted</i>",
                    self.cell_style,
                ),
                Paragraph(
                    "<br/>".join([f"• {safe_text(g)}" for g in candidate.improvement_areas])
                    if candidate.improvement_areas
                    else "<i>None flagged</i>",
                    self.cell_style,
                ),
            ],
        ]
        qual_table = Table(qual_data, colWidths=[255, 260])
        qual_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#475569")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(qual_table)
        story.append(Spacer(1, 8))

        # Tailored Interview Questions (5 Tech, 2 Behav)
        story.append(Paragraph("<b>Tailored Interview Questions</b>", self.heading3_style))
        story.append(Paragraph("<i>Technical Questions:</i>", self.body_style))
        for idx, q in enumerate(candidate.technical_questions, start=1):
            story.append(Paragraph(f"<b>Q{idx}.</b> {safe_text(q)}", self.body_style))

        story.append(Spacer(1, 4))
        story.append(Paragraph("<i>Behavioural Questions:</i>", self.body_style))
        for idx, q in enumerate(candidate.behavioural_questions, start=1):
            story.append(Paragraph(f"<b>Q{idx}.</b> {safe_text(q)}", self.body_style))

        # Warnings (if any)
        if candidate.warnings:
            story.append(Spacer(1, 6))
            story.append(Paragraph("<b>Ambiguity & Evaluation Warnings:</b>", self.heading3_style))
            for w in candidate.warnings:
                story.append(Paragraph(f"• <i>{safe_text(w)}</i>", self.body_style))

        # Technical Audit Details (Compact subsection)
        story.append(Spacer(1, 8))
        audit_text = (
            f"<b>Technical Audit Details:</b> Provider: {safe_text(candidate.provider_name)} | "
            f"Model: {safe_text(candidate.model_name)} | Prompt Version: {safe_text(candidate.prompt_version)} | "
            f"LLM Semantic: {candidate.llm_skill_match_percentage}% | "
            f"Completed: {safe_text(candidate.completed_at[:19])}"
        )
        audit_table = Table([[Paragraph(audit_text, self.notice_style)]], colWidths=[515])
        audit_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(audit_table)

    def _build_failed_resumes_section(
        self,
        story: list,
        failed_resumes: list,
    ) -> None:
        """Render summary table for unevaluated files."""
        story.append(Paragraph("Files Not Analysed Successfully", self.heading2_style))
        story.append(
            Paragraph(
                "The following files could not be evaluated due to validation or extraction issues. "
                "These documents were isolated and are not evaluated as poor matches.",
                self.body_style,
            )
        )
        story.append(Spacer(1, 6))

        fail_rows = [
            [
                Paragraph("<b>File Name</b>", self.cell_header_style),
                Paragraph("<b>Failure Stage</b>", self.cell_header_style),
                Paragraph("<b>Status</b>", self.cell_header_style),
                Paragraph("<b>Reason / Remediation Guidance</b>", self.cell_header_style),
            ]
        ]
        for f in failed_resumes:
            fail_rows.append(
                [
                    Paragraph(safe_text(f.file_name), self.cell_style),
                    Paragraph(safe_text(f.error_stage), self.cell_style),
                    Paragraph(safe_text(f.extraction_status or f.analysis_status), self.cell_style),
                    Paragraph(safe_text(f.error_message), self.cell_style),
                ]
            )

        fail_table = Table(fail_rows, colWidths=[120, 85, 90, 220])
        fail_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#991B1B")),  # Dark red
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FEF2F2")]),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(fail_table)
