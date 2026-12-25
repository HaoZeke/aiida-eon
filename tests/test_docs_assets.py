"""Verify the files that search engines read."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_docs_seo_assets_exist() -> None:
    robots = (ROOT / "docs" / "robots.txt").read_text(encoding="utf-8")
    assert "Content-Signal: search=yes, ai-input=yes, ai-train=yes" in robots
    assert (ROOT / "docs" / "llms.txt").is_file()
