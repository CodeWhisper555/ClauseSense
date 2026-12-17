"""Pack loading, schema validation, and guided vs law-backed coverage detection."""

from __future__ import annotations

import json
from pathlib import Path

from config import CATEGORIES, LAWS_DIR, PACKS_DIR
from schemas import PackConfig


def missing_document_notice(filename: str) -> str:
    """Return the exact contract message when a referenced PDF is missing."""
    return f"Document not added: {filename}"


def load_pack(
    pack_id: str,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
) -> PackConfig:
    """Load and validate packs/<pack_id>/pack.json and compute coverage_level."""
    p_dir = packs_dir or PACKS_DIR
    l_dir = laws_dir or LAWS_DIR
    pack_path = p_dir / pack_id / "pack.json"
    if not pack_path.is_file():
        raise FileNotFoundError(f"Pack config not found: {pack_path}")

    raw_data = json.loads(pack_path.read_text(encoding="utf-8"))
    pack = PackConfig.model_validate({**raw_data, "pack_id": pack_id})

    # Verify topic_keywords exist for every checklist item except "other"
    for item in pack.checklist:
        if item != "other" and item not in pack.topic_keywords:
            raise ValueError(f"Pack '{pack_id}' missing topic_keywords for checklist item '{item}'")

    missing = [
        doc.file
        for doc in pack.documents
        if not (l_dir / doc.file).is_file()
    ]
    pack.missing_documents = missing

    # A pack is law-backed only when declared law-backed, has >=1 doc, and all PDFs exist
    if (
        raw_data.get("coverage_level") == "law-backed"
        and len(pack.documents) > 0
        and len(missing) == 0
    ):
        pack.coverage_level = "law-backed"
    else:
        pack.coverage_level = "guided"

    return pack


def load_all_packs(
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
) -> dict[str, PackConfig]:
    """Load all category packs configured in config.CATEGORIES plus any new folder in packs/."""
    p_dir = packs_dir or PACKS_DIR
    l_dir = laws_dir or LAWS_DIR
    packs: dict[str, PackConfig] = {}
    ordered_ids: list[str] = list(CATEGORIES.keys())
    if p_dir.is_dir():
        for entry in sorted(p_dir.iterdir(), key=lambda p: p.name):
            if entry.is_dir() and (entry / "pack.json").is_file() and entry.name not in ordered_ids:
                ordered_ids.append(entry.name)

    for pack_id in ordered_ids:
        if (p_dir / pack_id / "pack.json").is_file():
            packs[pack_id] = load_pack(pack_id, packs_dir=p_dir, laws_dir=l_dir)
    return packs
