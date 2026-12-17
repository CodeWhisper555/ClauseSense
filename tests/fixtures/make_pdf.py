"""Deterministic minimal PDF generator for synthetic unit tests (never real law text)."""

from __future__ import annotations

from pathlib import Path


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_synthetic_pdf(pages_lines: list[list[str]]) -> bytes:
    """Create a valid, pypdf-readable PDF in memory from lines per page."""
    objects: list[bytes] = []

    # Object 1: Catalog, Object 2: Pages (placeholder kids filled after pages)
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    page_obj_nums: list[int] = []
    # Reserve slot for object 2
    objects.append(b"")

    font_obj_num = 3
    objects.append(
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    )

    next_num = 4
    for lines in pages_lines:
        content_ops = ["BT", "/F1 11 Tf", "50 760 Td", "14 TL"]
        for idx, line in enumerate(lines):
            escaped = _pdf_escape(line)
            if idx == 0:
                content_ops.append(f"({escaped}) Tj")
            else:
                content_ops.append(f"T* ({escaped}) Tj")
        content_ops.append("ET")
        stream_bytes = "\n".join(content_ops).encode("latin-1", errors="replace")

        content_num = next_num
        page_num = next_num + 1
        next_num += 2
        page_obj_nums.append(page_num)

        objects.append(
            f"{content_num} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )
        objects.append(
            f"{page_num} 0 obj\n<< /Type /Page /Parent 2 0 R "
            f"/MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_obj_num} 0 R >> >> "
            f"/Contents {content_num} 0 R >>\nendobj\n".encode("ascii")
        )

    kids = " ".join(f"{n} 0 R" for n in page_obj_nums)
    objects[1] = (
        f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {len(page_obj_nums)} >>\nendobj\n"
    ).encode("ascii")

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(out)


def write_synthetic_pdf(path: Path, pages_lines: list[list[str]]) -> Path:
    """Write a synthetic test PDF to path and return it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build_synthetic_pdf(pages_lines))
    return path
