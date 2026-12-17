"""Procedural guidance loader reading packs/<id>/procedure.json only."""

from __future__ import annotations

import json
from pathlib import Path

from config import PACKS_DIR
from schemas import ProcedureStep

GAP_NOTICE = "Not verified, ask legal aid"


def load_procedure(
    pack_id: str,
    packs_dir: Path | None = None,
) -> list[ProcedureStep]:
    """Read packs/<pack_id>/procedure.json without inventing missing entries."""
    p_dir = packs_dir or PACKS_DIR
    proc_path = p_dir / pack_id / "procedure.json"
    if not proc_path.is_file():
        return []
    raw = json.loads(proc_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return []
    steps: list[ProcedureStep] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        steps.append(
            ProcedureStep(
                step=str(item.get("step") or GAP_NOTICE),
                what_follows=str(item.get("what_follows") or GAP_NOTICE),
                documents=[str(d) for d in (item.get("documents") or [])],
                source=str(item.get("source") or GAP_NOTICE),
                last_verified=str(item.get("last_verified") or GAP_NOTICE),
            )
        )
    return steps


def get_procedure_summary(
    pack_id: str,
    packs_dir: Path | None = None,
) -> dict[str, object]:
    """Return steps, what-follows, and documents with explicit gap fallback."""
    steps = load_procedure(pack_id, packs_dir=packs_dir)
    if not steps:
        return {
            "steps": [],
            "what_follows": [],
            "documents": [],
            "has_verified_procedure": False,
            "gap_notice": GAP_NOTICE,
        }
    return {
        "steps": [
            {
                "step": s.step,
                "source": s.source,
                "last_verified": s.last_verified,
            }
            for s in steps
        ],
        "what_follows": [
            {
                "what_follows": s.what_follows,
                "source": s.source,
                "last_verified": s.last_verified,
            }
            for s in steps
        ],
        "documents": [
            {
                "documents": s.documents or [GAP_NOTICE],
                "source": s.source,
                "last_verified": s.last_verified,
            }
            for s in steps
        ],
        "has_verified_procedure": True,
        "gap_notice": GAP_NOTICE,
    }
