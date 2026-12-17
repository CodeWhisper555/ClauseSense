"""Offline retrieval threshold evaluation script (zero LLM calls).

Reads eval/testset.jsonl and PACK_THRESHOLDS from config.py; never modifies config.py.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Callable

import numpy as np

from config import BASE_DIR, INDEX_CACHE_DIR, LAWS_DIR, PACKS_DIR, PACK_THRESHOLDS
from knowledge.index import PackIndex, build_or_load_index, embed_texts
from knowledge.packs import load_pack
from knowledge.retrieve import allowed_jurisdictions

DEFAULT_TESTSET_PATH = BASE_DIR / "eval" / "testset.jsonl"


def load_testset(path: Path | None = None) -> list[dict[str, str]]:
    """Load JSONL evaluation rows from eval/testset.jsonl."""
    target = path or DEFAULT_TESTSET_PATH
    rows: list[dict[str, str]] = []
    for line in target.read_text(encoding="utf-8").splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        obj = json.loads(cleaned)
        rows.append(
            {
                "pack_id": str(obj["pack_id"]),
                "label": str(obj["label"]),
                "state": str(obj.get("state", "Other")),
                "query": str(obj["query"]),
            }
        )
    return rows


def _top_score_for_query(
    query: str,
    state: str,
    pack_index: PackIndex,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
) -> float:
    if not pack_index.chunks or len(pack_index.embeddings) == 0:
        return 0.0
    _, allowed = allowed_jurisdictions(state)
    allowed_indices = [
        idx for idx, ch in enumerate(pack_index.chunks) if ch.jurisdiction in allowed
    ]
    if not allowed_indices:
        return 0.0
    q_vec = embed_texts([query], embedder=embedder)
    filtered = pack_index.embeddings[allowed_indices]
    scores = (q_vec @ filtered.T).reshape(-1)
    return float(np.max(scores))


def _summary_stats(values: list[float]) -> dict[str, float]:
    if not values:
        return {"count": 0.0, "min": 0.0, "p50": 0.0, "p90": 0.0, "max": 0.0}
    arr = np.asarray(values, dtype=np.float32)
    return {
        "count": float(len(values)),
        "min": round(float(np.min(arr)), 4),
        "p50": round(float(np.percentile(arr, 50)), 4),
        "p90": round(float(np.percentile(arr, 90)), 4),
        "max": round(float(np.max(arr)), 4),
    }


def evaluate_testset(
    testset_path: Path | None = None,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
    indexes: dict[str, PackIndex] | None = None,
) -> dict[str, dict[str, object]]:
    """Score matching vs unrelated queries per pack and suggest thresholds (zero LLM calls)."""
    rows = load_testset(testset_path)
    by_pack: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_pack[row["pack_id"]].append(row)

    report: dict[str, dict[str, object]] = {}
    for pack_id, pack_rows in sorted(by_pack.items()):
        pack = load_pack(pack_id, packs_dir=packs_dir or PACKS_DIR, laws_dir=laws_dir or LAWS_DIR)
        configured_threshold = PACK_THRESHOLDS.get(pack_id)

        if pack.coverage_level == "guided" and pack_id not in (indexes or {}):
            report[pack_id] = {
                "configured_threshold": configured_threshold,
                "suggested_threshold": None,
                "matching": _summary_stats([]),
                "unrelated": _summary_stats([]),
                "status": "guided_no_pdfs",
            }
            continue

        pack_index = (
            indexes[pack_id]
            if indexes and pack_id in indexes
            else build_or_load_index(
                pack_id,
                packs_dir=packs_dir or PACKS_DIR,
                laws_dir=laws_dir or LAWS_DIR,
                cache_dir=cache_dir or INDEX_CACHE_DIR,
                embedder=embedder,
            )
        )

        match_scores: list[float] = []
        unrelated_scores: list[float] = []
        for item in pack_rows:
            score = _top_score_for_query(
                item["query"],
                item["state"],
                pack_index=pack_index,
                embedder=embedder,
            )
            if item["label"] == "match":
                match_scores.append(score)
            else:
                unrelated_scores.append(score)

        match_stats = _summary_stats(match_scores)
        unrel_stats = _summary_stats(unrelated_scores)
        suggested = round((unrel_stats["p90"] + match_stats["min"]) / 2.0, 4)
        report[pack_id] = {
            "configured_threshold": configured_threshold,
            "suggested_threshold": suggested,
            "matching": match_stats,
            "unrelated": unrel_stats,
            "status": "evaluated",
        }
    return report


def main() -> None:
    report = evaluate_testset()
    for pack_id, stats in report.items():
        print(f"=== Pack: {pack_id} (configured={stats['configured_threshold']}) ===")
        print(f"  Status             : {stats['status']}")
        print(f"  Matching scores    : {stats['matching']}")
        print(f"  Unrelated scores   : {stats['unrelated']}")
        print(f"  Suggested threshold: {stats['suggested_threshold']}")


if __name__ == "__main__":
    main()
