"""Deterministic mock LLM provider for local testing and offline verification."""

import json
from typing import Optional

from ai.enums import MockScenario
from ai.exceptions import EmptyLLMResponseError, InvalidLLMResponseError
from ai.providers.base import LLMProvider, LLMProviderResponse


class MockLLMProvider(LLMProvider):
    """Mock LLM provider producing deterministic, synthetic structured responses."""

    def __init__(
        self,
        scenario: str | MockScenario = MockScenario.AVERAGE_MATCH,
        model_name: str = "mock-model-v1",
    ) -> None:
        self._scenario = (
            scenario.value if isinstance(scenario, MockScenario) else str(scenario)
        )
        self._model_name = model_name

    @property
    def provider_name(self) -> str:
        return "mock"

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def scenario(self) -> str:
        return self._scenario

    @scenario.setter
    def scenario(self, value: str | MockScenario) -> None:
        self._scenario = (
            value.value if isinstance(value, MockScenario) else str(value)
        )

    def generate(self, system_prompt: str, user_prompt: str) -> LLMProviderResponse:
        """Return synthetic response matching the configured scenario."""
        if self._scenario == MockScenario.GOOD_MATCH.value:
            payload = {
                "required_skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "CI/CD"],
                "matching_skills": ["Python", "FastAPI", "Docker", "PostgreSQL"],
                "missing_skills": ["CI/CD"],
                "strengths": [
                    "Extensive 5+ years experience designing Python microservices with FastAPI",
                    "Strong background in relational schema design and PostgreSQL query tuning",
                    "Demonstrated containerization expertise with Docker in multi-stage builds",
                ],
                "improvement_areas": [
                    "Limited explicit evidence of enterprise CI/CD pipeline automation (GitHub Actions / GitLab CI)",
                ],
                "llm_skill_match_percentage": 80,
                "justification": (
                    "Candidate strongly satisfies 4 out of 5 required technical skills with documented "
                    "production achievements. Only automated CI/CD pipeline configuration is unevidenced."
                ),
                "technical_questions": [
                    "How have you designed asynchronous REST endpoints in FastAPI to maintain sub-50ms latency under high load?",
                    "Can you explain your approach to database indexing and query optimization in PostgreSQL for heavy write workloads?",
                    "How do you structure multi-stage Docker builds to minimize image surface area and attack vector in production?",
                    "What strategies have you used to manage database migrations safely during zero-downtime deployments?",
                    "How would you integrate automated unit and integration test stages into a CI/CD pipeline?",
                ],
                "behavioural_questions": [
                    "Describe a time you resolved a major production bottleneck under strict client deadlines.",
                    "How do you collaborate across teams when technical requirements between developers and product managers diverge?",
                ],
                "warnings": [],
            }
            content = json.dumps(payload, indent=2)

        elif self._scenario == MockScenario.AVERAGE_MATCH.value:
            payload = {
                "required_skills": ["Python", "AWS", "Kubernetes", "SQL", "Terraform", "Kafka"],
                "matching_skills": ["Python", "SQL", "AWS", "Kafka"],
                "missing_skills": ["Kubernetes", "Terraform"],
                "strengths": [
                    "Solid Python scripting and backend data processing foundation",
                    "Experience operating AWS S3 and RDS instances in enterprise settings",
                    "Demonstrated streaming data handling with Apache Kafka",
                ],
                "improvement_areas": [
                    "Lacks practical experience with Kubernetes cluster management or Helm charts",
                    "No demonstrated Infrastructure as Code (IaC) experience using Terraform",
                ],
                "llm_skill_match_percentage": 65,
                "justification": (
                    "Candidate demonstrates moderate alignment, fulfilling core programming and cloud basics (4 of 6 skills). "
                    "However, Kubernetes and Terraform requirements represent crucial modern infrastructure gaps."
                ),
                "technical_questions": [
                    "How do you handle message ordering and consumer group rebalancing when scaling Apache Kafka consumers?",
                    "Can you walk through your experience configuring AWS RDS read replicas and failover policies?",
                    "How would you containerize your Python backend services if asked to prepare them for container orchestration?",
                    "Explain how you structure SQL transactions to avoid deadlocks under concurrent execution.",
                    "What approaches do you recommend for provisioning cloud infrastructure programmatically?",
                ],
                "behavioural_questions": [
                    "Tell me about a situation where you had to quickly learn an unfamiliar technology stack to meet a delivery milestone.",
                    "How do you communicate complex architectural trade-offs to non-technical stakeholders?",
                ],
                "warnings": [
                    "Candidate resume lacks explicit mentions of Infrastructure as Code; skills may require hands-on onboarding.",
                ],
            }
            content = json.dumps(payload, indent=2)

        elif self._scenario == MockScenario.POOR_MATCH.value:
            payload = {
                "required_skills": ["C++", "Embedded Systems", "RTOS", "CAN Bus", "Firmware Debugging"],
                "matching_skills": ["C++"],
                "missing_skills": ["Embedded Systems", "RTOS", "CAN Bus", "Firmware Debugging"],
                "strengths": [
                    "Academic coursework and introductory algorithmic understanding of C++",
                ],
                "improvement_areas": [
                    "No verifiable embedded systems, microcontroller, or low-level driver development experience",
                    "No demonstrated real-time operating system (RTOS) or automotive communication (CAN Bus) background",
                    "Missing hardware-in-the-loop and oscilloscope/JTAG firmware debugging exposure",
                ],
                "llm_skill_match_percentage": 20,
                "justification": (
                    "Candidate exhibits substantial misalignment with the role requirements, evidencing only 1 of 5 "
                    "core competencies. The candidate's background is primarily general application programming rather than embedded firmware."
                ),
                "technical_questions": [
                    "How do you manage memory allocation and pointer safety in modern C++ to prevent memory leaks?",
                    "What are the key differences between preemptive scheduling and cooperative scheduling in an RTOS environment?",
                    "How would you approach debugging an intermittent timing issue on a micro-controller lacking a full serial log?",
                    "Explain the basic arbitration mechanism used by CAN Bus protocols to resolve packet collisions.",
                    "What measures do you implement to ensure determinism and prevent priority inversion in embedded tasks?",
                ],
                "behavioural_questions": [
                    "Describe an experience where you realized you lacked required technical domain knowledge and how you adapted.",
                    "How do you handle receiving critical code review feedback on fundamental architectural approaches?",
                ],
                "warnings": [
                    "Candidate background demonstrates critical gaps across 80% of core mandatory embedded requirements.",
                ],
            }
            content = json.dumps(payload, indent=2)

        elif self._scenario == MockScenario.EMPTY_REQUIRED_SKILLS.value:
            payload = {
                "required_skills": [],
                "matching_skills": [],
                "missing_skills": [],
                "strengths": ["Demonstrates broad domain communication and general problem-solving"],
                "improvement_areas": ["Specific technical stack needs clarification"],
                "llm_skill_match_percentage": 72,
                "justification": "General background evaluated semantically due to broad JD specifications.",
                "technical_questions": [
                    "Question 1 regarding system architecture?",
                    "Question 2 regarding API design?",
                    "Question 3 regarding unit testing strategy?",
                    "Question 4 regarding database choice?",
                    "Question 5 regarding monitoring and observability?",
                ],
                "behavioural_questions": [
                    "Behavioural question 1 regarding teamwork?",
                    "Behavioural question 2 regarding ownership?",
                ],
                "warnings": [
                    "No distinct technical requirements found in Job Description.",
                ],
            }
            content = json.dumps(payload, indent=2)

        elif self._scenario == MockScenario.MALFORMED.value:
            content = "```json\n{\n  'required_skills': ['Python',\n  'matching_skills': UNTERMINATED JSON STRING"

        elif self._scenario == "empty-response":
            content = "   "

        else:
            raise ValueError(f"Unknown mock scenario: {self._scenario}")

        return LLMProviderResponse(
            content=content,
            provider_name=self.provider_name,
            model_name=self.model_name,
        )
