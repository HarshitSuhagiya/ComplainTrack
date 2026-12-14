"""LangChain provider construction and schema-constrained task calls."""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel

from complain_track.config import Settings
from complain_track.models import CaseExtraction, CaseSummary, CustomerEmail
from complain_track.prompts import EMAIL_PROMPT, EXTRACTION_PROMPT, SUMMARY_PROMPT


def create_chat_model(settings: Settings) -> BaseChatModel:
    """CREATE THE CONFIGURED LANGCHAIN CHAT MODEL FOR OPENAI OR GEMINI."""
    if settings.provider == "openai":
        # IMPORT ONLY THE SELECTED PROVIDER INTEGRATION TO AVOID UNNECESSARY SETUP WORK.
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=settings.model,
            temperature=settings.temperature,
            max_tokens=settings.max_output_tokens,
            max_retries=2,
        )
    if settings.provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=settings.model,
            temperature=settings.temperature,
            max_output_tokens=settings.max_output_tokens,
            max_retries=2,
        )
    raise ValueError(f"Unsupported provider: {settings.provider}")


class ComplainTasks:
    """DISTINCT LLM TASKS BUILT FROM LANGCHAIN PROMPT TEMPLATES AND PYDANTIC SCHEMAS."""
    def __init__(self, model: BaseChatModel) -> None:
        """BIND EACH INDEPENDENT TASK PROMPT TO ITS CORRESPONDING PYDANTIC OUTPUT SCHEMA."""
        
        # LANGCHAIN VALIDATES/PARSES EACH STRUCTURED RESPONSE INTO ITS REQUESTED MODEL TYPE.
        self._extract = EXTRACTION_PROMPT | model.with_structured_output(CaseExtraction)
        self._email = EMAIL_PROMPT | model.with_structured_output(CustomerEmail)
        self._summary = SUMMARY_PROMPT | model.with_structured_output(CaseSummary)
    
    def extract(self, source_file: str, document_text: str) -> CaseExtraction:
        """RUN THE FIRST WORKFLOW STAGE AND RETURN VALIDATED CASE FACTS."""
        return self._extract.invoke({"source_file": source_file, "document_text": document_text})

    def customer_email(self, case_data: dict, document_text: str) -> CustomerEmail:
        """GENERATE A CUSTOMER EMAIL DRAFT GROUNDED IN SOURCE TEXT AND VALIDATED EXTRACTION."""
        return self._email.invoke({"case_data": case_data, "document_text": document_text})

    def case_summary(self, case_data: dict, document_text: str) -> CaseSummary:
        """GENERATE A MANAGEMENT SUMMARY AS ITS OWN LLM TASK."""
        return self._summary.invoke({"case_data": case_data, "document_text": document_text})