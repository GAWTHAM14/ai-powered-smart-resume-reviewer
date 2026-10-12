# Layer 5: PDF Reporting — AI-Powered Smart Resume Reviewer

## 1. Executive Summary & Purpose

The **PDF Reporting Layer** provides an automated, executive-grade PDF export pipeline for the **AI-Powered Smart Resume Reviewer**. It compiles job descriptions, structured candidate evaluations, skill-match comparisons, tailored interview questions, and isolated failure records into a cleanly formatted, paginated, and distributable PDF document.

The reporting architecture is completely decoupled from database sessions, raw uploaded files, and lower-level execution models:
- **Detached Boundaries:** Extracts all required data from SQLite into detached Pydantic reporting models before closing database sessions.
- **In-Memory Rendering:** Built on ReportLab Platypus (`reportlab>=4.2,<5.0`) generating reports in-memory (`io.BytesIO`) without persisting PDF bytes to disk or database.
- **Privacy Enforcement:** Excludes raw candidate text, full resumes, internal prompts, database internals, and stack traces.
- **Human-in-the-Loop Governance:** Prominently frames the mandatory Responsible-Use Notice and presents candidates strictly in "Review order: Skill-match percentage, highest to lowest", without automated ranking or shortlisting labels.

---

## 2. Traceability to Architectural Refinements

| Refinement | Focus | Implementation |
| :--- | :--- | :--- |
| **Refinement 1** | XML Entity Escaping | Centralized `safe_text()` escapes `<`, `>`, `&`, `"`, and `'` for all dynamic text before ReportLab `Paragraph` parsing. |
| **Refinement 2** | Nullable Persistence Fallbacks | Safely defaults missing failure fields: `error_stage="UNKNOWN"`, `error_message="The file could not be analysed successfully."`. Zero internal exception or stack trace leaks. |
| **Refinement 3** | ReportOutput Consistency | Validates `byte_size == len(content)`, `mime_type == "application/pdf"`, `content.startswith(b"%PDF")`, `file_name.endswith(".pdf")`, and `byte_size > 0`. |
| **Refinement 4** | Safe Filename Pattern | Enforces `resume_review_report_job_<job_id>.pdf`. Never builds filenames directly from user-entered titles. |
| **Refinement 5** | Tested Numbered Canvas | Uses a two-pass `NumberedCanvas` accumulating page states to render accurate "Page X of Y" footers and running headers. |
| **Refinement 6** | Missing Title Fallback | Safely falls back to `"Untitled Job"` if `job_title` is blank or `None`. Zero `None` displays in the PDF. |
| **Refinement 7** | Review Order Standard | Orders candidates by calculated skill-match percentage descending, labeled strictly as *"Review order: Skill-match percentage, highest to lowest"*. Omits forbidden terms (*Rank*, *Top candidate*, *Best candidate*, *Recommended candidate*, *Shortlisted candidate*). |
| **Refinement 8** | CandidateReportItem Validation | Validates match percentages (0–100), non-empty justifications, exactly 5 technical questions, exactly 2 behavioural questions, non-empty analysis ID, and file name. |
| **Refinement 9** | Reporting Exception Hierarchy | Implements `ReportJobNotFoundError`, `ReportNotEligibleError`, `NoSuccessfulAnalysesError`, `ReportDataError`, and `PDFGenerationError` derived from `ReportingError`. |
| **Refinement 10**| Streamlit Performance & Caching | Implements explicit "Prepare PDF Report" action with session caching keyed by `job_id` and `job.updated_at`. Zero generation on unrelated reruns; zero ORMs or SQLite byte persistence. |
| **Refinement 11**| Job Eligibility Rules | Restricts reporting eligibility to `COMPLETED` and `PARTIALLY_COMPLETED` jobs having $\ge 1$ candidate analysis. Rejects `CREATED`, `PROCESSING`, `FAILED`, and `ARCHIVED`. |
| **Refinement 12**| Detached Pydantic Boundary | Converts all entities into detached Pydantic reporting models within `ReportingDataService` before closing database sessions. The PDF generator never receives ORMs or active connections. |

---

## 3. Architecture & Data Flow

```
┌─────────────────────────────────────────────────────────────┐
│                 Streamlit Presentation Layer                │
│                           (app.py)                          │
└──────────────┬───────────────────────────────▲──────────────┘
               │ 1. Request Report             │ 5. Return ReportOutput
               ▼                               │    (in-memory bytes)
┌──────────────────────────────────────────────┴──────────────┐
│                       ReportService                         │
│                  (reporting/report_service.py)              │
└──────────────┬───────────────────────────────▲──────────────┘
               │ 2. Fetch Data                 │ 4. Generate PDF
               ▼                               │
┌──────────────────────────────┐ ┌─────────────┴──────────────┐
│     ReportingDataService     │ │      PdfReportGenerator     │
│ (reporting/data_service.py)  │ │ (reporting/pdf_generator.py)│
└──────────────┬───────────────┘ └─────────────────────────────┘
               │ Queries DB & converts
               │ to detached ReportInput
               ▼
┌──────────────────────────────┐
│       SQLite Database        │
│   (Job, Resume, Analysis)    │
└──────────────────────────────┘
```

---

## 4. Package Structure

```
reporting/
├── __init__.py               # Public exports (ReportService, PdfReportGenerator, ReportingDataService, models, exceptions)
├── exceptions.py             # Domain exception hierarchy (ReportingError and specialized subclasses)
├── models.py                 # Detached Pydantic contracts (ReportInput, CandidateReportItem, FailedResumeReportItem, ReportOutput)
├── data_service.py           # Database query coordinator, eligibility verifier, and model detachment
├── pdf_generator.py          # ReportLab Platypus PDF generator, safe_text helper, NumberedCanvas
└── report_service.py         # High-level pipeline coordinator and UI eligibility checker
```

---

## 5. Safe Text Escaping Helper (`safe_text`)

ReportLab `Paragraph` interprets text as XML-like markup (`<font>`, `<b>`, `<i>`). If dynamic user inputs or LLM outputs contain characters like `<`, `>`, `&`, or quotes (e.g. `C++ & Python <FastAPI>`), unescaped strings crash the ReportLab parser.

`reporting/pdf_generator.py` implements a centralized escaping helper:
```python
def safe_text(val: Any) -> str:
    """Escape text for ReportLab Paragraph XML parsing and convert falsy values to safe defaults."""
    if val is None:
        return ""
    text_str = str(val).strip()
    if not text_str:
        return ""
    return escape(text_str, entities={'"': "&quot;", "'": "&apos;"})
```
All dynamic strings—including job titles, descriptions, candidate filenames, strengths, missing skills, questions, and failure messages—are processed through `safe_text()` before entering ReportLab Flowables.

---

## 6. Two-Pass Numbered Canvas Pagination

ReportLab standard canvases do not natively know the total page count during single-pass rendering. To avoid inaccurate total-page indicators, `reporting/pdf_generator.py` uses a custom `NumberedCanvas` that overrides `showPage` and `save`:

1. **Pass 1:** Saves flowable layout states and page operations while tracking `_pageNumber`.
2. **Pass 2 (`save` callback):** Re-traverses each saved page canvas, draws running headers ("AI Resume Review Report | Job #<id>") and footers ("Page X of Y | Confidential - For Internal Hiring Review Only"), and closes the document.

---

## 7. Data Contracts

### 7.1 `CandidateReportItem`
- `resume_id` (int): Identifier of the resume record.
- `file_name` (str): Resume filename.
- `calculated_percentage` (int): Overlap score (0–100).
- `llm_percentage` (int): Semantic score (0–100).
- `fit_category` (str): Fit category label.
- `justification` (str): Non-empty rationale.
- `skills_matched`, `skills_missing`, `skills_identified` (List[str]): Extracted skills.
- `strengths`, `improvement_areas` (List[str]): Strengths and areas for growth.
- `technical_questions` (List[str]): Exactly 5 technical questions.
- `behavioural_questions` (List[str]): Exactly 2 behavioural questions.
- `warnings` (List[str]): Non-blocking notices.

### 7.2 `FailedResumeReportItem`
- `resume_id` (int): Resume ID.
- `file_name` (str): File name.
- `error_stage` (str): Defaults safely to `"UNKNOWN"` if null.
- `error_message` (str): Defaults safely to `"The file could not be analysed successfully."` if null.

### 7.3 `ReportInput`
- `job_id` (int): Job ID.
- `job_title` (str): Optional; `display_job_title` property defaults to `"Untitled Job"` when blank.
- `job_description` (str): Position requirements.
- `job_status` (str): Job status.
- `created_at` (str): Timestamp.
- `candidates` (List[CandidateReportItem]): At least 1 candidate required.
- `failed_resumes` (List[FailedResumeReportItem]): Optional failure records.

### 7.4 `ReportOutput`
- `content` (bytes): In-memory PDF bytes.
- `byte_size` (int): Verified to match `len(content)`.
- `mime_type` (str): Strictly `"application/pdf"`.
- `file_name` (str): Safe format `resume_review_report_job_<job_id>.pdf`.

---

## 8. PDF Layout Structure

1. **Cover / Document Header:**
   - Title: "Executive Evaluation Report"
   - Metadata: Job Title, Job ID, Status, Generation Date, Total Candidates Evaluated.
2. **Responsible-Use Notice:**
   - Outlined callout box emphasizing human review and prohibiting employment decisions based solely on automated indicators.
3. **Job Description Summary:**
   - Position requirements wrapped in clean paragraph styles.
4. **Candidate Comparison Summary Table:**
   - Clear banner: *"Review order: Skill-match percentage, highest to lowest"*.
   - Tabular summary of Candidate File, Overlap Match %, Semantic Fit %, Fit Category, Matched Skills, and Missing Skills.
5. **Detailed Candidate Evaluations:**
   - Each candidate begins on a new page (`PageBreak`).
   - Match Scorecards (Calculated vs. Semantic).
   - Justification analysis.
   - Strengths & Improvement Areas.
   - Exactly 5 Technical Questions.
   - Exactly 2 Behavioural Questions.
   - Identified Warnings (if any).
6. **Failed Resumes Summary (if applicable):**
   - Resumes that encountered extraction or AI errors.
   - Displays File Name, Safe Stage, and Safe Failure Message.

---

## 9. Exception Hierarchy

All reporting-related exceptions inherit from `ReportingError`:
- `ReportJobNotFoundError`: Raised when the requested `job_id` does not exist.
- `ReportNotEligibleError`: Raised when job status is not eligible (`CREATED`, `PROCESSING`, `FAILED`, `ARCHIVED`).
- `NoSuccessfulAnalysesError`: Raised when an eligible job has 0 successful candidate analyses.
- `ReportDataError`: Raised when persisted report data violates Pydantic constraints.
- `PDFGenerationError`: Raised if ReportLab encounters a rendering fault.

---

## 10. Streamlit Integration & Caching

Per Refinement 10, reports are not generated unnecessarily on every Streamlit rerun:
- The UI renders an explicit **"📄 Prepare PDF Report"** button when `ReportService.is_eligible(job)` is `True`.
- The generated `ReportOutput` is stored in `st.session_state["prepared_report"]` tagged with `job_id` and `updated_at`.
- If the job data changes or another job is selected, the cached report is invalidated immediately.
- Once prepared, a primary **"⬇️ Download resume_review_report_job_<id>.pdf"** button is displayed.
- Generated bytes are never persisted in SQLite.

---

## 11. Testing & Verification

### Running Unit Tests
```powershell
.venv\Scripts\python.exe -m pytest tests/test_reporting_models.py tests/test_reporting_data_service.py tests/test_pdf_generator.py tests/test_report_service.py -v
```

### Running Full Regression Suite
```powershell
.venv\Scripts\python.exe -m pytest -v
```

### Running Manual Verification
```powershell
.venv\Scripts\python.exe scripts/manual_report_test.py
.venv\Scripts\python.exe scripts/manual_ui_smoke_test.py
```
