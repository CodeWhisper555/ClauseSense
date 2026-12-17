"""Per-pack section-aware PDF chunking, all-MiniLM-L6-v2 embedding, and disk cache."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
from pypdf import PdfReader

from config import (
    EMBEDDING_MODEL_ID,
    INDEX_CACHE_DIR,
    INDEX_CHUNK_OVERLAP,
    INDEX_CHUNK_WORDS,
    LAWS_DIR,
    PACKS_DIR,
)
from knowledge.packs import load_pack
from language.normalize import normalize_text
from schemas import LawChunk, PackConfig, PackDocument

_SECTION_HEADING_RE = re.compile(
    r"^(?:"
    r"(?:section|sec\.?|article|art\.?|chapter|clause|para(?:graph)?)\s+[A-Za-z0-9.\-]+"
    r"|\d+[A-Z]?(?:\.\d+)*\.\s+[A-Z].+"
    r"|[A-Z][A-Z0-9\s,&/\-]{5,80}$"
    r")",
    re.IGNORECASE,
)

_MODEL_CACHE: dict[str, object] = {}


@dataclass
class PackIndex:
    """In-memory handle to a per-pack chunk + embedding index."""

    pack_id: str
    index_key: str
    chunks: list[LawChunk] = field(default_factory=list)
    embeddings: np.ndarray = field(default_factory=lambda: np.zeros((0, 384), dtype=np.float32))
    from_cache: bool = False


def get_embedding_model() -> object:
    """Lazily load and cache SentenceTransformer(all-MiniLM-L6-v2)."""
    if EMBEDDING_MODEL_ID not in _MODEL_CACHE:
        from sentence_transformers import SentenceTransformer

        _MODEL_CACHE[EMBEDDING_MODEL_ID] = SentenceTransformer(EMBEDDING_MODEL_ID)
    return _MODEL_CACHE[EMBEDDING_MODEL_ID]


def embed_texts(
    texts: list[str],
    embedder: Callable[[list[str]], np.ndarray] | None = None,
) -> np.ndarray:
    """Embed texts using mean pooling + L2 normalization via all-MiniLM-L6-v2."""
    if not texts:
        return np.zeros((0, 384), dtype=np.float32)

    if embedder is not None:
        vecs = np.asarray(embedder(texts), dtype=np.float32)
    else:
        model = get_embedding_model()
        vecs = np.asarray(
            model.encode(texts, normalize_embeddings=True, show_progress_bar=False),  # type: ignore[attr-defined]
            dtype=np.float32,
        )

    if vecs.ndim == 1:
        vecs = vecs.reshape(1, -1)
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return (vecs / norms).astype(np.float32)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            block = fh.read(65536)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def compute_pack_index_key(
    pack_id: str,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
) -> str:
    """Compute stable SHA-256 cache key over pack.json and all referenced PDFs."""
    p_dir = packs_dir or PACKS_DIR
    l_dir = laws_dir or LAWS_DIR
    pack_path = p_dir / pack_id / "pack.json"
    pack = load_pack(pack_id, packs_dir=p_dir, laws_dir=l_dir)

    hasher = hashlib.sha256()
    hasher.update(pack_path.read_bytes())
    hasher.update(EMBEDDING_MODEL_ID.encode("utf-8"))
    hasher.update(f"{INDEX_CHUNK_WORDS}:{INDEX_CHUNK_OVERLAP}".encode("utf-8"))

    for doc in sorted(pack.documents, key=lambda d: d.file):
        pdf_path = l_dir / doc.file
        hasher.update(doc.file.encode("utf-8"))
        if pdf_path.is_file():
            hasher.update(_sha256_file(pdf_path).encode("utf-8"))
        else:
            hasher.update(b"MISSING")
    return hasher.hexdigest()[:24]


def _is_section_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return False
    if re.match(
        r"^(?:section|sec\.?|article|art\.?|chapter|clause)\s+[A-Za-z0-9.\-]+",
        stripped,
        re.IGNORECASE,
    ):
        return True
    if re.match(r"^\d+[A-Z]?(?:\.\d+)*\.\s+[A-Za-z].+", stripped):
        return True
    if stripped.isupper() and 2 <= len(stripped.split()) <= 12 and any(c.isalpha() for c in stripped):
        return True
    return False


def split_pages_into_sections(pages: list[tuple[int, str]]) -> list[tuple[str, int, str]]:
    """Split page-numbered text into (section_title, start_page, section_body) blocks."""
    sections: list[tuple[str, int, str]] = []
    cur_title = "Preamble"
    cur_page = pages[0][0] if pages else 1
    cur_lines: list[str] = []

    for page_num, page_text in pages:
        for raw_line in page_text.splitlines():
            line = normalize_text(raw_line)
            if not line:
                continue
            if _is_section_heading(line):
                if cur_lines:
                    sections.append((cur_title, cur_page, " ".join(cur_lines)))
                    cur_lines = []
                cur_title = line[:120]
                cur_page = page_num
                cur_lines.append(line)
            else:
                if not cur_lines:
                    cur_page = page_num
                cur_lines.append(line)

    if cur_lines:
        sections.append((cur_title, cur_page, " ".join(cur_lines)))
    return sections


def chunk_section(
    doc: PackDocument,
    section_title: str,
    start_page: int,
    section_text: str,
    chunk_words: int = INDEX_CHUNK_WORDS,
    overlap: int = INDEX_CHUNK_OVERLAP,
    start_idx: int = 0,
) -> list[LawChunk]:
    """Chunk a single section into <=chunk_words blocks with overlap, never crossing sections."""
    words = section_text.split()
    if not words:
        return []
    step = max(1, chunk_words - overlap)
    chunks: list[LawChunk] = []
    pos = 0
    local_num = 0
    while pos < len(words):
        piece = words[pos : pos + chunk_words]
        chunk_text = " ".join(piece).strip()
        if chunk_text:
            local_num += 1
            chunks.append(
                LawChunk(
                    chunk_id=f"{doc.file}::s{start_idx}_{local_num}",
                    doc=doc.file,
                    doc_name=doc.doc_name,
                    section=section_title,
                    page=start_page,
                    jurisdiction=doc.jurisdiction,
                    source_url=doc.source_url,
                    last_verified=doc.last_verified,
                    applicability_note=doc.applicability_note,
                    text=chunk_text,
                    word_count=len(piece),
                )
            )
        if pos + chunk_words >= len(words):
            break
        pos += step
    return chunks


def _extract_pdf_pages(pdf_path: Path) -> list[tuple[int, str]]:
    reader = PdfReader(str(pdf_path))
    pages: list[tuple[int, str]] = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = normalize_text(page.extract_text() or "")
        if txt:
            pages.append((idx, txt))
    return pages


def chunk_pack_documents(
    pack: PackConfig,
    laws_dir: Path | None = None,
) -> list[LawChunk]:
    """Extract and section-chunk all available PDFs referenced by a pack."""
    l_dir = laws_dir or LAWS_DIR
    all_chunks: list[LawChunk] = []
    for doc in pack.documents:
        pdf_path = l_dir / doc.file
        if not pdf_path.is_file():
            continue
        pages = _extract_pdf_pages(pdf_path)
        if not pages:
            continue
        sections = split_pages_into_sections(pages)
        for sec_idx, (sec_title, sec_page, sec_body) in enumerate(sections, start=1):
            all_chunks.extend(
                chunk_section(
                    doc=doc,
                    section_title=sec_title,
                    start_page=sec_page,
                    section_text=sec_body,
                    start_idx=sec_idx,
                )
            )
    return all_chunks


def load_or_extract_chunks(
    pack_id: str,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
) -> list[LawChunk]:
    """Load cached section chunks or extract them from PDFs without running embeddings."""
    p_dir = packs_dir or PACKS_DIR
    l_dir = laws_dir or LAWS_DIR
    c_dir = cache_dir or INDEX_CACHE_DIR

    pack = load_pack(pack_id, packs_dir=p_dir, laws_dir=l_dir)
    index_key = compute_pack_index_key(pack_id, packs_dir=p_dir, laws_dir=l_dir)

    full_meta_path = c_dir / f"{pack_id}_{index_key}.json"
    if full_meta_path.is_file():
        raw_chunks = json.loads(full_meta_path.read_text(encoding="utf-8"))
        return [LawChunk.model_validate(item) for item in raw_chunks]

    chunks_cache_path = c_dir / f"{pack_id}_{index_key}_chunks.json"
    if chunks_cache_path.is_file():
        raw_chunks = json.loads(chunks_cache_path.read_text(encoding="utf-8"))
        return [LawChunk.model_validate(item) for item in raw_chunks]

    chunks = chunk_pack_documents(pack, laws_dir=l_dir)
    c_dir.mkdir(parents=True, exist_ok=True)
    chunks_cache_path.write_text(
        json.dumps([c.model_dump() for c in chunks], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return chunks


def is_index_cached(
    pack_id: str,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
) -> bool:
    """Return True if the full embeddings index for this pack is cached on disk."""
    p_dir = packs_dir or PACKS_DIR
    l_dir = laws_dir or LAWS_DIR
    c_dir = cache_dir or INDEX_CACHE_DIR
    index_key = compute_pack_index_key(pack_id, packs_dir=p_dir, laws_dir=l_dir)
    return (c_dir / f"{pack_id}_{index_key}.json").is_file() and (
        c_dir / f"{pack_id}_{index_key}.npz"
    ).is_file()


def build_or_load_index(
    pack_id: str,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
    force_rebuild: bool = False,
) -> PackIndex:
    """Build or load cached per-pack section chunks + normalized embeddings."""
    p_dir = packs_dir or PACKS_DIR
    l_dir = laws_dir or LAWS_DIR
    c_dir = cache_dir or INDEX_CACHE_DIR

    pack = load_pack(pack_id, packs_dir=p_dir, laws_dir=l_dir)
    index_key = compute_pack_index_key(pack_id, packs_dir=p_dir, laws_dir=l_dir)

    meta_path = c_dir / f"{pack_id}_{index_key}.json"
    vec_path = c_dir / f"{pack_id}_{index_key}.npz"

    if not force_rebuild and meta_path.is_file() and vec_path.is_file():
        raw_chunks = json.loads(meta_path.read_text(encoding="utf-8"))
        chunks = [LawChunk.model_validate(item) for item in raw_chunks]
        with np.load(vec_path) as data:
            embeddings = np.asarray(data["embeddings"], dtype=np.float32)
        return PackIndex(
            pack_id=pack_id,
            index_key=index_key,
            chunks=chunks,
            embeddings=embeddings,
            from_cache=True,
        )

    chunks = (
        chunk_pack_documents(pack, laws_dir=l_dir)
        if force_rebuild
        else load_or_extract_chunks(pack_id, packs_dir=p_dir, laws_dir=l_dir, cache_dir=c_dir)
    )
    texts = [c.text for c in chunks]
    embeddings = embed_texts(texts, embedder=embedder)

    c_dir.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(
        json.dumps([c.model_dump() for c in chunks], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    np.savez_compressed(vec_path, embeddings=embeddings)

    return PackIndex(
        pack_id=pack_id,
        index_key=index_key,
        chunks=chunks,
        embeddings=embeddings,
        from_cache=False,
    )
