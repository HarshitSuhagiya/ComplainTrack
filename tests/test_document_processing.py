import hashlib
import json
from pathlib import Path

from complain_track.config import Paths, Settings
from complain_track.docs_process import process_document
from complain_track.models import CaseExtraction, CaseStatus, CaseSummary, ComplaintCategory


class TasksWithEmailFailure:
    def extract(self, source_file: str, document_text: str) -> CaseExtraction:
        return CaseExtraction(
            customer_name="Sample Customer",
            email="sample@example.test",
            phone_number=None,
            product_or_service="Sample service",
            complaint_category=ComplaintCategory.TECHNICAL_SUPPORT,
            issue_description="The service stops working after a restart.",
            resolution_provided=None,
            is_complaint=True,
            escalation_required=None,
            supporting_document_available=False,
            overall_case_status=CaseStatus.OPEN,
        )

    def customer_email(self, case_data: dict, document_text: str):
        raise RuntimeError("simulated email failure")

    def case_summary(self, case_data: dict, document_text: str) -> CaseSummary:
        return CaseSummary(
            case_overview="The customer reports a recurring service issue.",
            key_issue="The service stops working after a restart.",
            action_taken="Support restarted the service.",
            current_status="Open.",
            recommended_next_action="Investigate the recurring issue.",
        )


def test_process_document_keeps_successful_output_and_removes_stale_artifacts(
    tmp_path: Path,
) -> None:
    input_dir = tmp_path / "data"
    paths = Paths(input_dir=input_dir, output_dir=tmp_path / "output")
    source = input_dir / "case.txt"
    source.parent.mkdir(parents=True)
    source.write_text("Support restarted the service. It stopped again.", encoding="utf-8")
    settings = Settings(
        provider="gemini",
        model="test-model",
        temperature=0,
        max_output_tokens=100,
        max_document_chars=40000,
        max_workers=1,
        log_level="INFO",
    )

    stem = "case_" + hashlib.sha256(b"case.txt").hexdigest()[:8]
    stale_email = paths.emails_dir / f"{stem}.md"
    stale_email.parent.mkdir(parents=True)
    stale_email.write_text("stale draft", encoding="utf-8")

    result = process_document(source, paths, settings, TasksWithEmailFailure())

    assert result.processing_status == "partial"
    assert result.email_output is None
    assert result.summary_output is not None
    assert "/structured_data/" in result.structured_output
    assert not stale_email.exists()
    error = json.loads((paths.errors_dir / f"{stem}.json").read_text(encoding="utf-8"))
    assert "customer_email" in error["error"]
