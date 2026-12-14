from pathlib import Path

from complain_track.ingestion import discover_documents, extract_text


def test_discover_documents_filters_and_sorts_supported_files(tmp_path: Path) -> None:
    (tmp_path / "b.PDF").write_bytes(b"pdf placeholder")
    (tmp_path / "A.txt").write_text("complaint", encoding="utf-8")
    (tmp_path / "skip.csv").write_text("ignored", encoding="utf-8")

    assert [path.name for path in discover_documents(tmp_path)] == ["A.txt", "b.PDF"]


def test_extract_text_normalizes_and_reports_truncation(tmp_path: Path) -> None:
    source = tmp_path / "complaint.txt"
    source.write_text("  First line  \n\n Second line \n", encoding="utf-8")

    extracted = extract_text(source, max_chars=15)

    assert extracted.text == "First line\n\nSec"
    assert extracted.truncated is True
