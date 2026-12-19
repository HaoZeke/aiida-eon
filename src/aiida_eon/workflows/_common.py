"""Shared WorkChain helpers."""

from __future__ import annotations

from aiida.orm import Dict

from ..jobs import fold_main


def force_job(parameters: dict | None, job: str) -> Dict:
    """Copy INI sections, fold ``main`` into ``Main``, and pin ``Main.job``."""
    sections = fold_main(dict(parameters or {}))
    main = dict(sections.get("Main") or {})
    main["job"] = job
    sections["Main"] = main
    return Dict(dict=sections)
