import asyncio
import sys
from pathlib import Path

import pytest

from scripts.enrich import main


def test_enrich_cli_wires_empty_store_and_reports_zero_counts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    excel_path = tmp_path / "properties.xlsx"
    raw_dir = tmp_path / "raw"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "enrich.py",
            "--excel",
            str(excel_path),
            "--raw-dir",
            str(raw_dir),
            "--postal-codes",
            "59000,59800",
            "--batch-limit",
            "5",
            "--ttl-days",
            "7",
        ],
    )

    asyncio.run(main())

    output = capsys.readouterr().out
    assert "Detail enrichment complete" in output
    assert "Enriched:        0" in output
    assert "Skipped fresh:   0" in output
    assert "Failures:        0" in output
    assert excel_path.exists()
