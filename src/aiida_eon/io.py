"""eOn file adapters.

INI authorship is ``eon_schema.config.write_ini``, the same function
``rgpycrumbs.eon.helpers.write_eon_config`` wraps. ``results.dat`` goes
through ``eon_schema.jobs.results_dat_to_dict``. Saddle status codes
come from ``chemparseplot.parse.eon.saddle_search.EONSaddleStatus``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from chemparseplot.parse.eon.saddle_search import EONSaddleStatus
from eon_schema.config import format_ini_value, read_ini, write_ini
from rgpycrumbs.eon.helpers import write_eon_config

try:
    from eon_schema.jobs import results_dat_to_dict as _schema_results_dat_to_dict
except ImportError:  # eon-schema < 0.2.3 (PyPI 0.2.2 has no jobs module)
    _schema_results_dat_to_dict = None

IniSections = dict[str, dict[str, Any]]

RESULTS_SCHEMA = "eon.results.v1"
COMPATIBILITY_SCHEMA = "eon.compatibility.v1"
RESULTS_COMPATIBILITY = {
    "con_spec_version": 3,
    "readcon_min_version": "0.14.7",
    "eon_schema_min_version": "0.2.0",
    "rgpycrumbs_min_version": "1.10.4",
    "chemparseplot_min_version": "1.9.17",
}

_REQUIRED_ENGINE_COMPAT_KEYS = frozenset(
    {
        "schema",
        "protocol_version",
        "abi_version",
        "layout_version",
    }
)

_TIMING_KEYS = frozenset({"time_seconds", "user_time", "system_time"})
_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def compatibility_record(parsed: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Return the versioned stack identity carried by an eOn result.

    The raw ``results.dat`` keys remain at the top level. This nested record is
    the queryable provenance surface for consumers that need to reject an
    artifact without inspecting filenames or the execution environment.
    Missing engine build fields stay ``None`` rather than being inferred from
    package versions.
    """
    values = parsed or {}
    stamp = values.get("engine_compatibility")
    if isinstance(stamp, str):
        try:
            decoded = json.loads(stamp)
            stamp = decoded if isinstance(decoded, Mapping) else None
        except json.JSONDecodeError:
            stamp = None

    has_complete_stamp = (
        isinstance(stamp, Mapping)
        and stamp.get("schema") == COMPATIBILITY_SCHEMA
        and _REQUIRED_ENGINE_COMPAT_KEYS.issubset(stamp.keys())
    )

    if has_complete_stamp:
        assert isinstance(stamp, Mapping)
        return {
            "schema": COMPATIBILITY_SCHEMA,
            "readcon": {
                "spec_version": stamp.get(
                    "readconSpecVersion",
                    values.get(
                        "compatibility_con_spec_version",
                        RESULTS_COMPATIBILITY["con_spec_version"],
                    ),
                ),
                "min_version": stamp.get(
                    "readconMinVersion",
                    values.get(
                        "compatibility_readcon_min_version",
                        RESULTS_COMPATIBILITY["readcon_min_version"],
                    ),
                ),
            },
            "eon_schema": {
                "min_version": stamp.get(
                    "eonSchemaMinVersion",
                    values.get(
                        "compatibility_eon_schema_min_version",
                        RESULTS_COMPATIBILITY["eon_schema_min_version"],
                    ),
                )
            },
            "rgpycrumbs": {
                "min_version": stamp.get(
                    "rgpycrumbsMinVersion",
                    values.get(
                        "compatibility_rgpycrumbs_min_version",
                        RESULTS_COMPATIBILITY["rgpycrumbs_min_version"],
                    ),
                )
            },
            "chemparseplot": {
                "min_version": stamp.get(
                    "chemparseplotMinVersion",
                    values.get(
                        "compatibility_chemparseplot_min_version",
                        RESULTS_COMPATIBILITY["chemparseplot_min_version"],
                    ),
                )
            },
            "engine": {
                "id": stamp.get("engine_id", values.get("potential_type", "")),
                "version": stamp.get("engine_version", values.get("engine_version")),
                "protocol_version": stamp["protocol_version"],
                "abi_version": stamp["abi_version"],
                "layout_version": stamp["layout_version"],
                "build_identity": stamp.get(
                    "build_identity", values.get("engine_build_identity")
                ),
            },
        }

    return {
        "schema": COMPATIBILITY_SCHEMA,
        "readcon": {
            "spec_version": values.get(
                "compatibility_con_spec_version",
                RESULTS_COMPATIBILITY["con_spec_version"],
            ),
            "min_version": values.get(
                "compatibility_readcon_min_version",
                RESULTS_COMPATIBILITY["readcon_min_version"],
            ),
        },
        "eon_schema": {
            "min_version": values.get(
                "compatibility_eon_schema_min_version",
                RESULTS_COMPATIBILITY["eon_schema_min_version"],
            )
        },
        "rgpycrumbs": {
            "min_version": values.get(
                "compatibility_rgpycrumbs_min_version",
                RESULTS_COMPATIBILITY["rgpycrumbs_min_version"],
            )
        },
        "chemparseplot": {
            "min_version": values.get(
                "compatibility_chemparseplot_min_version",
                RESULTS_COMPATIBILITY["chemparseplot_min_version"],
            )
        },
        "engine": {
            "id": values.get("engine_id", values.get("potential_type", "")),
            "version": values.get("engine_version"),
            "protocol_version": values.get("engine_protocol_version"),
            "layout_version": values.get("engine_layout_version"),
            "abi_version": values.get("engine_abi_version"),
            "build_identity": values.get("engine_build_identity"),
        },
    }


def parse_con_frame_metadata(text: str) -> dict[str, Any] | None:
    """Extract readcon spec-3 JSON frame metadata from CON header lines, if present."""
    for line in text.splitlines()[:4]:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            stripped = stripped.lstrip("#").strip()
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start == -1 or end <= start:
            continue
        try:
            decoded = json.loads(stripped[start : end + 1])
        except json.JSONDecodeError:
            continue
        if isinstance(decoded, dict):
            return decoded
    return None


def _parse_scalar(raw: str) -> Any:
    if "." in raw or "e" in raw.lower():
        try:
            return float(raw)
        except ValueError:
            pass
    try:
        return int(raw)
    except ValueError:
        return raw


def _local_results_dat_to_dict(text: str) -> dict[str, Any]:
    """Same contract as eon_schema.jobs.results_dat_to_dict plus last-token keys."""
    results: dict[str, Any] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        if _KEY_RE.match(parts[-1]) and (
            len(parts) > 2 or not _KEY_RE.match(parts[0])
        ):
            key = parts[-1]
            raw = " ".join(parts[:-1])
        else:
            key = parts[1]
            raw = parts[0]
        results[key] = raw if " " in raw else _parse_scalar(raw)
    return results


def results_dat_to_dict(text: str) -> dict[str, Any]:
    """Parse ``results.dat``.

    Prefers ``eon_schema.jobs.results_dat_to_dict`` (0.2.3+). PyPI 0.2.2
    has no jobs module, so the local implementation matches that
    contract and restores multi-word ``termination_reason_text``.
    """
    if _schema_results_dat_to_dict is None:
        parsed = _local_results_dat_to_dict(text)
    else:
        parsed = dict(_schema_results_dat_to_dict(text) or {})
        for line in text.splitlines():
            parts = line.split()
            if len(parts) > 2 and parts[-1] in {
                "termination_reason_text",
                "engine_compatibility",
            }:
                parsed[parts[-1]] = " ".join(parts[:-1])
        for key, value in list(parsed.items()):
            if (
                isinstance(value, str)
                and " " not in value
                and key
                not in {"termination_reason_text", "engine_compatibility"}
            ):
                parsed[key] = _parse_scalar(value)
    if not parsed:
        return {}
    return {
        "schema": RESULTS_SCHEMA,
        "compatibility": dict(RESULTS_COMPATIBILITY),
        "compatibility_record": compatibility_record(parsed),
        **parsed,
    }


def _merge_result_line(extras: dict[str, Any], line: str) -> None:
    """Merge one value-key line without the results.dat envelope."""
    parsed = results_dat_to_dict(line)
    for key in ("schema", "compatibility", "compatibility_record"):
        parsed.pop(key, None)
    extras.update(parsed)


def parse_fd_table(text: str) -> dict[str, Any]:
    """Parse finite_difference ``results.dat`` (header + two-column table)."""
    header: list[str] | None = None
    rows: list[list[float]] = []
    extras: dict[str, Any] = {}
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        if len(parts) >= 2 and parts[1] in _TIMING_KEYS:
            _merge_result_line(extras, line)
            continue
        if header is None:
            header = parts
            continue
        try:
            rows.append([float(item) for item in parts])
        except ValueError:
            _merge_result_line(extras, line)
    if header is None and not rows and not extras:
        return {}
    out: dict[str, Any] = {
        "schema": RESULTS_SCHEMA,
        "compatibility": dict(RESULTS_COMPATIBILITY),
        "compatibility_record": compatibility_record(extras),
        "table": rows,
        **extras,
    }
    if header is not None:
        out["table_header"] = header
    return out


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        token = value.strip()
        try:
            return int(token, 10)
        except ValueError:
            try:
                number = float(token)
            except ValueError:
                return None
            if number.is_integer():
                return int(number)
    return None


def _as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, float) and value in (0.0, 1.0):
        return bool(int(value))
    if isinstance(value, str):
        token = value.strip().lower()
        if token in {"1", "true", "yes", "t"}:
            return True
        if token in {"0", "false", "no", "f"}:
            return False
    return None


def job_failed(parsed: Mapping[str, Any]) -> bool:
    """True when results.dat reports a failed client job.

    Saddle / process-search codes are ``EONSaddleStatus`` (GOOD == 0).
    """
    reason = _as_int(parsed.get("termination_reason"))
    if reason is not None and reason != EONSaddleStatus.GOOD.value:
        return True
    if _as_bool(parsed.get("good")) is False:
        return True
    return _as_bool(parsed.get("converged")) is False


def parse_results_dat(text: str, style: str = "value_key") -> dict[str, Any]:
    """Dispatch on the job's ``results_style``."""
    if style == "fd_table":
        return parse_fd_table(text)
    return results_dat_to_dict(text)
    # empty style is filled by the caller when the body has no tokens


def empty_results() -> dict[str, Any]:
    """Envelope for a client job whose results.dat has no scalars."""
    return {
        "schema": RESULTS_SCHEMA,
        "compatibility": dict(RESULTS_COMPATIBILITY),
        "compatibility_record": compatibility_record({}),
    }


def _optional_energy(parsed: Mapping[str, Any], *keys: str) -> Any:
    """Return the first present value for ``keys``, or ``None`` if absent."""
    for key in keys:
        if key in parsed and parsed[key] is not None:
            return parsed[key]
    return None


def job_result_scalars(parsed: Mapping[str, Any]) -> dict[str, Any]:
    """JobResult-shaped view.

    Absent measurements (``termination_reason``, energetic quantities,
    barriers, prefactors, saddle displacement) stay ``None`` rather than
    silently defaulting to ``0.0`` so downstream AiiDA workflows can
    distinguish an incomplete/failed calculation from a measured zero.
    """
    potential_energy = _optional_energy(parsed, "potential_energy", "Energy")
    out: dict[str, Any] = {
        "status_code": parsed.get("termination_reason"),
        "status_text": parsed.get("termination_reason_text", ""),
        "job_type": parsed.get("job_type", ""),
        "potential_type": parsed.get("potential_type", ""),
        "random_seed": parsed.get("random_seed", -1),
        "potential_energy": potential_energy,
        "has_potential_energy": potential_energy is not None,
        "potential_energy_saddle": _optional_energy(parsed, "potential_energy_saddle"),
        "potential_energy_reactant": _optional_energy(
            parsed, "potential_energy_reactant"
        ),
        "potential_energy_product": _optional_energy(
            parsed, "potential_energy_product"
        ),
        "barrier_reactant_to_product": _optional_energy(
            parsed, "barrier_reactant_to_product"
        ),
        "barrier_product_to_reactant": _optional_energy(
            parsed, "barrier_product_to_reactant"
        ),
        "prefactor_reactant_to_product": _optional_energy(
            parsed, "prefactor_reactant_to_product"
        ),
        "prefactor_product_to_reactant": _optional_energy(
            parsed, "prefactor_product_to_reactant"
        ),
        "displacement_saddle_distance": _optional_energy(
            parsed, "displacement_saddle_distance"
        ),
        "force_calls": {
            "total": parsed.get("total_force_calls", parsed.get("force_calls", 0)),
            "minimization": parsed.get("force_calls_minimization", 0),
            "saddle": parsed.get("force_calls_saddle", 0),
            "prefactors": parsed.get("force_calls_prefactors", 0),
            "neb": parsed.get("force_calls_neb", 0),
        },
        "wall_time_seconds": parsed.get("time_seconds", 0.0),
        "user_time_seconds": parsed.get("user_time", 0.0),
        "system_time_seconds": parsed.get("system_time", 0.0),
        "compatibility": parsed.get(
            "compatibility_record", compatibility_record(parsed)
        ),
    }
    if "simulation_time" in parsed:
        out["simulation_time"] = parsed["simulation_time"]
        out["md_temperature"] = parsed.get("md_temperature", 0.0)
        out["has_dynamics"] = True
    if "Energy" in parsed:
        out["Energy"] = parsed["Energy"]
    if "Max_Force" in parsed:
        out["Max_Force"] = parsed["Max_Force"]
    if "table" in parsed:
        out["table"] = parsed["table"]
        out["table_header"] = parsed.get("table_header")
    return out


def link_label(name: str) -> str:
    """AiiDA link label: no leading underscore, no dots."""
    cleaned = name.replace(".", "_").replace("-", "_").replace("/", "_")
    cleaned = cleaned.lstrip("_")
    if not cleaned:
        return "file"
    if cleaned[0].isdigit():
        return f"n_{cleaned}"
    return cleaned


OUTPUT_CON_NAMES = (
    "min.con",
    "reactant.con",
    "product.con",
    "saddle.con",
    "mode.con",
    "displacement.con",
    "neb.con",
    "sp.con",
    "final.con",
    "out.con",
    "pos_out.con",
    "neb_maximage.con",
    "minimization.con",
    "climb.con",
)

__all__ = [
    "COMPATIBILITY_SCHEMA",
    "OUTPUT_CON_NAMES",
    "RESULTS_COMPATIBILITY",
    "RESULTS_SCHEMA",
    "EONSaddleStatus",
    "compatibility_record",
    "empty_results",
    "format_ini_value",
    "job_failed",
    "job_result_scalars",
    "link_label",
    "parse_con_frame_metadata",
    "parse_fd_table",
    "parse_results_dat",
    "read_ini",
    "results_dat_to_dict",
    "write_eon_config",
    "write_ini",
]
