from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from .models import StudentProfile


DEFAULT_WEAK_TOPICS = {
    "数学": ["计算", "应用题", "图形与空间"],
    "语文": ["阅读理解", "写作表达", "字词积累"],
    "英语": ["词汇", "句型", "阅读理解"],
    "科学": ["实验探究", "概念理解", "现象解释"],
}


def extract_docx_text(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml")
    except Exception:
        return ""

    root = ElementTree.fromstring(xml)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    return "\n".join(node.text or "" for node in root.findall(".//w:t", ns))


def load_student_profile(paths: list[Path] | None, subject: str = "") -> StudentProfile:
    texts: list[str] = []
    sources: list[str] = []
    for path in paths or []:
        if not path.exists():
            continue
        sources.append(str(path))
        if path.suffix.lower() == ".docx":
            texts.append(extract_docx_text(path))
        else:
            texts.append(path.read_text(encoding="utf-8", errors="ignore"))

    joined = "\n".join(texts)
    weak_topics = _extract_after_keywords(joined, ["薄弱", "待提升", "失分", "困难"])
    strengths = _extract_after_keywords(joined, ["优势", "掌握较好", "擅长"])

    if not weak_topics:
        weak_topics = DEFAULT_WEAK_TOPICS.get(subject, ["基础概念", "综合应用"])

    weekly_hours = 6
    hour_match = re.search(r"每周.{0,8}?(\d+)\s*(?:课时|小时)", joined)
    if hour_match:
        weekly_hours = max(1, min(20, int(hour_match.group(1))))

    target_level = "提升" if weak_topics else "达标"
    return StudentProfile(
        class_name="综合学情班级",
        target_level=target_level,
        weekly_hours=weekly_hours,
        weak_topics=weak_topics[:8],
        strengths=strengths[:8],
        raw_sources=sources,
    )


def _extract_after_keywords(text: str, keywords: list[str]) -> list[str]:
    found: list[str] = []
    for line in text.splitlines():
        clean = re.sub(r"\s+", "", line)
        if any(keyword in clean for keyword in keywords):
            parts = re.split(r"[：:，,、；;。.\s]+", clean)
            for part in parts:
                if 2 <= len(part) <= 16 and not any(k in part for k in keywords):
                    found.append(part)
    return list(dict.fromkeys(found))
