from __future__ import annotations

import re
from pathlib import Path

from .models import Document, TextBlock


META_RE = re.compile(r"教材-(?P<publisher>.*?)-(?P<subject>.*?)-(?P<grade>.*?)(?:\.md)?$")
PAGE_RE = re.compile(r"Pages\s+(?P<start>\d+)-(?P<end>\d+)\s*/\s*(?P<total>\d+)")


def infer_metadata(path: Path, text: str) -> dict[str, str]:
    match = META_RE.match(path.stem)
    metadata = {
        "publisher": match.group("publisher") if match else "",
        "subject": match.group("subject") if match else "",
        "grade": match.group("grade") if match else "",
        "title": path.stem,
    }

    for line in text.splitlines()[:30]:
        if line.startswith("# "):
            metadata["title"] = line[2:].strip()
            break
    return metadata


def parse_markdown(path: Path) -> Document:
    text = path.read_text(encoding="utf-8", errors="ignore")
    metadata = infer_metadata(path, text)
    blocks: list[TextBlock] = []
    current_page: int | None = None
    order = 0

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line == "---":
            continue

        page_match = PAGE_RE.search(line)
        if page_match:
            current_page = int(page_match.group("start"))

        block_type = "paragraph"
        heading_level = None
        content = line

        if line.startswith("#"):
            heading_level = min(len(line) - len(line.lstrip("#")), 6)
            content = line[heading_level:].strip()
            block_type = "title"
        elif line.startswith("|") and line.endswith("|"):
            block_type = "table"
        elif "<!-- image" in line:
            block_type = "image"
            content = "教材图片"
        elif "\\begin" in line or "$" in line or re.search(r"[=+\-×÷]\s*\d", line):
            block_type = "formula" if len(line) < 120 else "paragraph"

        if not content:
            continue

        order += 1
        blocks.append(
            TextBlock(
                block_id=f"B{order:05d}",
                type=block_type,
                content=content,
                page_no=current_page,
                heading_level=heading_level,
                reading_order=order,
                confidence=0.72 if block_type == "image" else 0.9,
                source_ref=f"{path.name}#{order}",
            )
        )

    return Document(
        document_id=path.stem,
        title=metadata["title"],
        source_path=str(path),
        subject=metadata["subject"],
        grade=metadata["grade"],
        publisher=metadata["publisher"],
        blocks=blocks,
        metadata=metadata,
    )
