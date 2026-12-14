"""PROCESS DOCUMENTS"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from complain_track.config import Paths, Settings
from complain_track.ingestion import extract_text
from complain_track.llm_client import ComplaintTasks
from complain_track.models import DocumentResult
from complain_track.outputs import (
    artifact_stem,
    write_email,
    write_error,
    write_json,
    write_summary,
)

logger = logging.getLogger(__name__)


def _result_from_extraction(
    source_file: str, data, status: str, *, source_truncated: bool = False, **kwargs
) -> DocumentResult:
    """MAP VALIDATED EXTRACTION FIELDS INTO THE COMMON BATCH-REPORT ROW."""
    return DocumentResult(
        source_file=source_file,
        processing_status=status,
        source_truncated=source_truncated,
        customer_name=data.customer_name,
        email=data.email,
        phone_number=data.phone_number,
        complaint_category=data.complaint_category.value,
        is_complaint=data.is_complaint,
        escalation_required=data.escalation_required,
        supporting_document_available=data.supporting_document_available,
        overall_case_status=data.overall_case_status.value,
        **kwargs,
    )


def process_document(
    path: Path, paths: Paths, settings: Settings, tasks: ComplaintTasks
) -> DocumentResult:
    """PROCESS ONE SOURCE FILE THROUGH EXTRACTION, THEN THE TWO GENERATED-CONTENT TASKS."""
    stem = artifact_stem(path.name)
    logger.info("Processing document: %s", path.name)

    # Remove outputs from earlier runs so a failed generation cannot leave a stale artifact.
    for stale_path in (
        paths.structured_dir / f"{stem}.json",
        paths.emails_dir / f"{stem}.md",
        paths.summaries_dir / f"{stem}.md",
        paths.errors_dir / f"{stem}.json",
    ):
        stale_path.unlink(missing_ok=True)

    try:
        # TEXT READING AND STRUCTURED EXTRACTION ARE THE SEQUENTIAL FIRST STAGE OF THE WORKFLOW.
        document = extract_text(path, settings.max_document_chars)
        extraction = tasks.extract(path.name, document.text)
        write_json(paths.structured_dir / f"{stem}.json", extraction)
    except Exception as exc:
        # PROVIDER EXCEPTIONS CAN ECHO REQUEST/DOCUMENT FRAGMENTS; KEEP PERSISTED DIAGNOSTICS SAFE.
        message = (
            f"{type(exc).__name__}: document could not be processed; check configuration and logs."
        )
        logger.error("Document processing failed for %s (%s)", path.name, type(exc).__name__)
        write_error(paths.errors_dir / f"{stem}.json", path.name, message)
        return DocumentResult(source_file=path.name, processing_status="failed", error=message)

    # USE JSON-COMPATIBLE VALUES TO PASS THE SAME NORMALIZED FACTS TO BOTH DOWNSTREAM PROMPTS.
    case_data = extraction.model_dump(mode="json")

    email_output = summary_output = None
    errors: list[str] = []

    # EMAIL AND SUMMARY BOTH DEPEND ON EXTRACTION BUT NOT ON EACH OTHER, SO RUN THEM CONCURRENTLY.
    with ThreadPoolExecutor(max_workers=min(2, settings.max_workers)) as executor:
        email_future = executor.submit(tasks.customer_email, case_data, document.text)
        summary_future = executor.submit(tasks.case_summary, case_data, document.text)
        # RESOLVE EACH TASK INDEPENDENTLY SO ONE OUTPUT CAN STILL BE KEPT IF THE OTHER FAILS.
        try:
            email = email_future.result()
            email_path = paths.emails_dir / f"{stem}.md"
            write_email(email_path, email.subject, email.body)
            email_output = email_path.as_posix()
        except Exception as exc:
            errors.append(
                f"customer_email: {type(exc).__name__}: generation failed; "
                "check configuration and logs."
            )
            logger.error(
                "Customer email generation failed for %s (%s)", path.name, type(exc).__name__
            )
        try:
            summary = summary_future.result()
            summary_path = paths.summaries_dir / f"{stem}.md"
            write_summary(summary_path, summary)
            summary_output = summary_path.as_posix()
        except Exception as exc:
            errors.append(
                f"case_summary: {type(exc).__name__}: generation failed; "
                "check configuration and logs."
            )
            logger.error(
                "Case summary generation failed for %s (%s)", path.name, type(exc).__name__
            )

    # PRESERVE THE SUCCESSFUL EXTRACTION AND MARK THE ROW PARTIAL IF EITHER GENERATION FAILED.
    status = "success" if not errors else "partial"
    error = "; ".join(errors) if errors else None
    if error:
        write_error(paths.errors_dir / f"{stem}.json", path.name, error)
    return _result_from_extraction(
        path.name,
        extraction,
        status,
        source_truncated=document.truncated,
        structured_output=(paths.structured_dir / f"{stem}.json").as_posix(),
        email_output=email_output,
        summary_output=summary_output,
        error=error,
    )
