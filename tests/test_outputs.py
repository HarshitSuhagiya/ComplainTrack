import csv
from pathlib import Path

from complain_track.config import Paths
from complain_track.models import DocumentResult
from complain_track.outputs import artifact_stem, write_report


def test_artifact_stem_is_safe_and_distinguishes_colliding_names() -> None:
    first = artifact_stem("case:one.txt")
    second = artifact_stem("case?one.txt")

    assert ":" not in first and "?" not in second
    assert first != second


def test_write_report_writes_truncation_and_status_fields(tmp_path: Path) -> None:
    paths = Paths(input_dir=tmp_path / "data", output_dir=tmp_path / "output")
    result = DocumentResult(
        source_file="case.txt",
        processing_status="partial",
        source_truncated=True,
        error="summary generation failed",
    )

    report = write_report(paths, [result])

    with report.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows[0]["processing_status"] == "partial"
    assert rows[0]["source_truncated"] == "True"
