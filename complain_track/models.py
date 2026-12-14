"""Validated data contracts for model outputs and batch results."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ComplaintCategory(StrEnum):
    """Allowed category labels used to normalize model extraction results."""

    BILLING = "billing"
    DELIVERY = "delivery"
    PRODUCT_QUALITY = "product_quality"
    TECHNICAL_SUPPORT = "technical_support"
    CUSTOMER_SERVICE = "customer_service"
    REFUND_OR_RETURN = "refund_or_return"
    OTHER = "other"
    UNKNOWN = "unknown"


class CaseStatus(StrEnum):
    """Controlled case-status values used by the extraction schema."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    UNKNOWN = "unknown"


class CaseExtraction(BaseModel):
    """Validated case facts; nullable fields preserve facts the source does not establish."""

    model_config = ConfigDict(extra="forbid")

    customer_name: str | None = Field(
        description="Name explicitly stated in the document, else null."
    )
    email: str | None = Field(description="Email explicitly stated in the document, else null.")
    phone_number: str | None = Field(
        description="Phone explicitly stated in the document, else null."
    )
    product_or_service: str | None = Field(description="Product or service involved, else null.")
    complaint_category: ComplaintCategory
    issue_description: str = Field(
        min_length=1, description="Brief source-grounded issue description."
    )
    resolution_provided: str | None = Field(description="Resolution already provided, else null.")
    is_complaint: bool = Field(description="Whether this document describes a customer complaint.")
    escalation_required: bool | None = Field(
        description="True/false only when explicit evidence exists; otherwise null (unknown)."
    )
    supporting_document_available: bool | None = Field(
        description="True/false only when the source says so; otherwise null (unknown)."
    )
    overall_case_status: CaseStatus
    evidence_notes: list[str] = Field(
        default_factory=list, description="Evidence or uncertainty notes."
    )


class CustomerEmail(BaseModel):
    """Structured customer-facing email draft returned by the email task."""

    model_config = ConfigDict(extra="forbid")

    subject: str = Field(min_length=1)
    body: str = Field(min_length=1)


class CaseSummary(BaseModel):
    """Structured internal summary separating completed actions from recommendations."""

    model_config = ConfigDict(extra="forbid")

    case_overview: str = Field(min_length=1)
    key_issue: str = Field(min_length=1)
    action_taken: str = Field(
        description="Action present in the source; do not imply future action occurred."
    )
    current_status: str = Field(min_length=1)
    recommended_next_action: str = Field(min_length=1)


class DocumentResult(BaseModel):
    """One CSV-ready result row for a successful, partial, or failed document."""

    source_file: str
    processing_status: Literal["success", "partial", "failed"]
    source_truncated: bool = False
    customer_name: str | None = None
    email: str | None = None
    phone_number: str | None = None
    complaint_category: str | None = None
    is_complaint: bool | None = None
    escalation_required: bool | None = None
    supporting_document_available: bool | None = None
    overall_case_status: str | None = None
    structured_output: str | None = None
    email_output: str | None = None
    summary_output: str | None = None
    error: str | None = None
