# AI-Analysis Layer — AI-Powered Smart Resume Reviewer

## 1. AI-Layer Purpose & Scope

The **AI-Analysis Layer** is the core cognitive engine of the **AI-Powered Smart Resume Reviewer**. It receives pre-extracted resume text and a Job Description, isolates untrusted text using explicit boundary delimiters, prompts an approved LLM provider for structured evaluation, normalizes extracted technical skills, computes deterministic match metrics, and returns a fully validated, persistence-ready evaluation contract.

> **Responsible-Use Notice:**  
> This application is strictly an **AI-assisted decision-support tool** for human recruiters and hiring managers. It **must not** make autonomous hiring, shortlisting, or rejection decisions. Final decisions require human review. In strict accordance with ethical AI standards, the AI layer prohibits and excludes protected or sensitive personal characteristics (such as age, gender, race, nationality, religion, disability, marital status, or health history) from all evaluations and interview questions.

---

## 2. Supported Business Requirements (FRD Traceability)

| Requirement ID | Name | AI-Layer Implementation |
| :--- | :--- | :--- |
| **FR-3** | AI-Based Resume Analysis | Implements prompt engineering, provider abstraction, JSON schema validation, and structured analysis (strengths, improvement areas, detected skills, justification). |
| **FR-4** | Candidate Fit Indicator | Derives deterministic fit category (`Good Match`, `Average Match`, `Poor Match`) using configurable percentage thresholds. |
| **FR-5** | Interview Question Generator | Validates exactly 5 technical questions probing JD skills and candidate experience, and exactly 2 behavioural questions assessing collaboration and problem-solving. Enforces anti-bias checks. |
| **FR-6.1** | Skill Match Percentage | Calculates deterministic exact-match percentage based on normalized required skills. Employs LLM semantic estimate as a fallback only when the required-skill list is empty. |
| **BR-1.5 / NFR-S3**| Privacy & Logging Protections | Prevents logging of candidate resumes, JDs, full prompts, or raw model completions. Employs safe metadata auditing only. |
| **BR-2.4 / BR-3.5**| Prompt-Injection Defense | Encloses untrusted JD and resume content inside `<job_description>` and `<resume>` tags with explicit system instructions to ignore embedded commands. |
| **Database Addendum**| Persistence Independence | Operates persistence-agnostically with zero database or ORM dependencies while carrying serialization-ready IDs (`analysis_id`, `job_id`, `resume_id`). |

---

## 3. Folder Structure

```
AI Powered Resume ShortLister/
├── .gitignore                    # Excludes virtual environments, secrets, logs, SQLite databases
├── .env.example                  # Environment configuration template
├── requirements-ai.txt           # Scoped AI-layer dependencies
├── README-ai.md                  # Comprehensive AI-layer documentation
├── ai/
│   ├── __init__.py               # Package exports (service, settings, enums, models)
│   ├── config.py                 # Pydantic Settings (thresholds, timeouts, token limits)
│   ├── enums.py                  # Domain enums (FitCategory, AnalysisStatus, MockScenario)
│   ├── exceptions.py             # User-safe exception hierarchy with root-cause chaining
│   ├── models.py                 # Pydantic v2 request, raw LLM, and final result contracts
│   ├── prompt_builder.py         # Prompt assembly, XML delimiters, prompt injection defense
│   ├── response_parser.py        # Markdown fence stripper, brace-matcher fallback, validator
│   ├── scoring.py                # Deterministic skill normalizer, symbol preservation, overlap scoring
│   ├── analysis_service.py       # Orchestration pipeline (prompt -> provider -> parse -> score -> result)
│   └── providers/
│       ├── __init__.py
│       ├── base.py               # Abstract LLMProvider interface & response dataclass
│       ├── mock_provider.py      # Deterministic MockLLMProvider (Good, Average, Poor, Malformed, Fallback)
│       └── gep_provider.py       # Enterprise GEP / OpenAI-compatible adapter skeleton
├── tests/
│   ├── __init__.py
│   ├── test_models.py            # Input/output validation and serialization tests
│   ├── test_prompt_builder.py    # Delimiter isolation, injection guard, sanitization tests
│   ├── test_response_parser.py   # Fence stripping, fallback extraction, question count tests
│   ├── test_scoring.py           # Normalization, C++/C#/Node.js preservation, overlap math tests
│   └── test_analysis_service.py  # End-to-end service orchestration and error-handling tests
└── scripts/
    └── manual_ai_test.py         # Interactive CLI harness and synthetic automated scenario runner
```

---

## 4. Environment & Python Setup

### Python Version Requirement
- **Python 3.12** is recommended and verified (`Python 3.12.4`). Compatible with Python 3.11+.

### Virtual Environment Setup (PowerShell / Windows)
From the project root:
```powershell
py -3.12 -m venv .venv
```

To run with the virtual environment interpreter directly (bypassing PowerShell execution policies):
```powershell
.venv\Scripts\python.exe --version
```

### Dependency Installation
Install the scoped AI-layer dependencies:
```powershell
.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
```

---

## 5. Environment Configuration (`.env`)

Create a local `.env` file from `.env.example`:
```powershell
copy .env.example .env
```

### Configuration Keys

| Variable | Description | Default |
| :--- | :--- | :--- |
| `LLM_PROVIDER` | LLM backend: `mock` (default) or `gep` | `mock` |
| `LLM_API_KEY` | API Key for GEP or OpenAI-compatible endpoint | `None` |
| `LLM_BASE_URL` | Base URL for GEP or OpenAI-compatible gateway | `None` |
| `LLM_MODEL` | Target LLM model identifier | `gpt-4o-mini` |
| `LLM_TIMEOUT_SECONDS` | HTTP request timeout in seconds | `30.0` |
| `LLM_MAX_OUTPUT_TOKENS` | Maximum tokens generated | `2500` |
| `LLM_TEMPERATURE` | Sampling temperature for deterministic generation | `0.1` |

---

## 6. Deterministic Scoring & Fit Thresholds

### Skill Normalization Rules
1. Whitespace is trimmed and string converted to lowercase for comparison.
2. Token separators (hyphens, slashes, underscores) are normalized to spaces (e.g. `front-end` -> `front end`, `CI/CD` -> `ci cd`).
3. **Critical Technical Symbols are strictly preserved:**
   - `C`
   - `C++`
   - `C#`
   - `.NET` (including `.net core`, `asp.net`)
   - `Node.js` (including `vue.js`, `react.js`)
4. Duplicate skills in required or matching lists are deduplicated while preserving original display casing and list ordering.

### Overlap Percentage Formula
$$\text{Skill Match Percentage} = \text{round}\left(\frac{\text{Number of Unique Matched Required Skills}}{\text{Total Number of Unique Required Skills}} \times 100\right)$$

- Clamped strictly between $0\%$ and $100\%$.
- Returned as an integer.
- **Fallback Rule:** If `required_skills` is empty (e.g., non-technical or unstructured JD), Python falls back to the validated `llm_skill_match_percentage` and attaches an explicit warning:  
  `"Empty required skills detected from Job Description. Calculated percentage fell back to LLM semantic estimate."`
- The LLM semantic estimate **never** overrides the deterministic score when structured required skills are present.

### Fit Category Thresholds
- **Good Match:** $75\% \le \text{Percentage} \le 100\%$
- **Average Match:** $50\% \le \text{Percentage} \le 74\%$
- **Poor Match:** $0\% \le \text{Percentage} \le 49\%$

---

## 7. Data Contracts

### Input Contract: `ResumeAnalysisRequest`
Passed by the upstream document-processing layer:
```json
{
  "analysis_id": "an-1001",
  "job_id": "job-42",
  "resume_id": "res-502",
  "file_name": "alex_rivera_resume.pdf",
  "job_description": "Senior Python Backend Engineer needed with 5+ years building scalable...",
  "resume_text": "Alex Rivera - Principal Engineer with 7 years architecting microservices...",
  "technical_question_count": 5,
  "behavioural_question_count": 2
}
```

### Output Contract: `ResumeAnalysisResult`
Consumed by the future persistence and presentation layers:
```json
{
  "analysis_id": "an-1001",
  "job_id": "job-42",
  "resume_id": "res-502",
  "file_name": "alex_rivera_resume.pdf",
  "status": "COMPLETED",
  "required_skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "CI/CD"],
  "matching_skills": ["Python", "FastAPI", "Docker", "PostgreSQL"],
  "missing_skills": ["CI/CD"],
  "strengths": [
    "Extensive 5+ years experience designing Python microservices with FastAPI",
    "Strong background in relational schema design and PostgreSQL query tuning"
  ],
  "improvement_areas": [
    "Limited explicit evidence of enterprise CI/CD pipeline automation"
  ],
  "calculated_skill_match_percentage": 80,
  "llm_skill_match_percentage": 80,
  "fit_category": "Good Match",
  "justification": "Candidate strongly satisfies 4 out of 5 required technical skills...",
  "technical_questions": [
    "How have you designed asynchronous REST endpoints in FastAPI to maintain sub-50ms latency under high load?",
    "Can you explain your approach to database indexing and query optimization in PostgreSQL for heavy write workloads?",
    "How do you structure multi-stage Docker builds to minimize image surface area and attack vector in production?",
    "What strategies have you used to manage database migrations safely during zero-downtime deployments?",
    "How would you integrate automated unit and integration test stages into a CI/CD pipeline?"
  ],
  "behavioural_questions": [
    "Describe a time you resolved a major production bottleneck under strict client deadlines.",
    "How do you collaborate across teams when technical requirements between developers and product managers diverge?"
  ],
  "warnings": [],
  "provider_name": "mock",
  "model_name": "gpt-4o-mini",
  "prompt_version": "resume-analysis-v1",
  "completed_at": "2026-10-08T14:42:45.440858+00:00"
}
```

---

## 8. Unit Testing & Verification

Execute the complete automated test suite using `pytest`:
```powershell
.venv\Scripts\python.exe -m pytest -v
```

### Test Suite Coverage (42 Tests):
- `tests/test_models.py`: Valid requests, minimum length bounds, invalid IDs, question count constraints, result serialization.
- `tests/test_prompt_builder.py`: XML delimiter checks, prompt-injection defense assertions, PII exclusion rules, null-byte sanitization.
- `tests/test_response_parser.py`: Code fence stripping, brace-matching recovery, malformed JSON rejections, question count enforcement, anti-discrimination checks.
- `tests/test_scoring.py`: C++, C#, .NET, Node.js preservation, duplicate skill handling, overlap math, threshold categorization, empty skill fallback.
- `tests/test_analysis_service.py`: Good/Average/Poor mock scenarios, malformed response handling, timeouts, empty responses, GEP configuration guards.

---

## 9. Manual Terminal Verification Harness

A standalone CLI script (`scripts/manual_ai_test.py`) allows verification without Streamlit.

### Automated Synthetic Scenarios
Verify each scenario non-interactively using synthetic test data:
```powershell
# Scenario A: Good Match (Expected: >= 75%, Good Match)
.venv\Scripts\python.exe scripts\manual_ai_test.py --sample good

# Scenario B: Average Match (Expected: 50-74%, Average Match)
.venv\Scripts\python.exe scripts\manual_ai_test.py --sample average

# Scenario C: Poor Match (Expected: < 50%, Poor Match)
.venv\Scripts\python.exe scripts\manual_ai_test.py --sample poor

# Scenario D: Malformed LLM Response (Expected: InvalidLLMResponseError controlled failure)
.venv\Scripts\python.exe scripts\manual_ai_test.py --sample malformed

# Scenario E: Empty Required Skills Fallback (Expected: Semantic score fallback with warning)
.venv\Scripts\python.exe scripts\manual_ai_test.py --sample empty-skills

# GEP Adapter Guard (Expected: AIConfigurationError when credentials missing)
.venv\Scripts\python.exe scripts\manual_ai_test.py --scenario gep --sample good
```

### Interactive Terminal Verification
To test with custom text inputs:
```powershell
.venv\Scripts\python.exe scripts\manual_ai_test.py --scenario mock-average
```
The script will prompt for multiline Job Description and Resume Text (terminated by typing `END` on a separate line).

---

## 10. Architectural Boundaries & Future Integration

1. **Document-Processing Layer Boundary:**  
   The AI layer receives only cleaned strings (`job_description`, `resume_text`). It does not import `pypdf`, read PDF bytes, decode files, or access disk paths.
2. **Persistence Layer Boundary:**  
   The AI layer does not import SQLAlchemy, open SQLite connections, or execute transactions. It accepts `job_id`, `resume_id`, and `analysis_id`, and produces a validated `ResumeAnalysisResult` that can be stored directly via `result.model_dump()` or `result.model_dump_json()`.
3. **Streamlit UI Boundary:**  
   The AI layer does not import Streamlit or reference `st.session_state`. Analysis services are invoked synchronously per candidate resume by the future application-service layer.
4. **GEP Endpoint Integration Status:**  
   The `GEPLLMProvider` skeleton adapter is implemented behind standard OpenAI-compatible client abstractions. Because corporate GEP gateway credentials, certificates, and proxy routing are not yet confirmed in the environment, **Mock mode remains the default**. GEP is not considered operational until real gateway credentials and network connectivity are validated.
