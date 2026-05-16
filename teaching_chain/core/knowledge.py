from __future__ import annotations

import hashlib
import re
from collections import defaultdict

from .models import Document, KnowledgePoint, TextBlock


NOISE = ("Source PDF", "Total pages", "Chunk pages", "版权所有", "责任编辑", "网址", "ISBN")
COGNITIVE = ["识记", "理解", "应用", "分析", "探究"]
DIFFICULTY = ["低", "中", "中高", "高"]


def build_knowledge_matrix(document: Document, max_points: int = 120) -> list[KnowledgePoint]:
    candidates = _candidate_blocks(document.blocks)
    chapters = _chapter_for_blocks(document.blocks)
    points: list[KnowledgePoint] = []
    seen: set[str] = set()

    for block in candidates:
        name = _point_name(block.content)
        key = re.sub(r"\W+", "", name)
        if len(key) < 3 or key in seen:
            continue
        seen.add(key)

        chapter = chapters.get(block.block_id, document.title)
        idx = len(points) + 1
        score = _stable_score(name + chapter)
        points.append(
            KnowledgePoint(
                kp_id=f"KP-{idx:04d}",
                name=name,
                chapter=chapter,
                source_file=document.source_path.rsplit("/", 1)[-1],
                source_ref=block.source_ref,
                evidence=block.content[:220],
                page_no=block.page_no,
                cognitive_level=COGNITIVE[int(score * 10) % len(COGNITIVE)],
                difficulty=DIFFICULTY[int(score * 13) % len(DIFFICULTY)],
                prerequisite_ids=[f"KP-{idx - 1:04d}"] if idx > 1 else [],
                next_ids=[],
                teaching_goal=_teaching_goal(document.subject, name),
                assessment_weight=0.0,
                weakness_score=round(0.25 + score * 0.65, 2),
                related_formulas=[block.content] if block.type == "formula" else [],
                related_figures=[block.source_ref] if block.type == "image" else [],
                related_examples=[block.content] if _is_example(block.content) else [],
            )
        )
        if len(points) >= max_points:
            break

    for prev, nxt in zip(points, points[1:]):
        prev.next_ids = [nxt.kp_id]

    _assign_weights(points)
    return points


def _candidate_blocks(blocks: list[TextBlock]) -> list[TextBlock]:
    result: list[TextBlock] = []
    for block in blocks:
        text = block.content.strip()
        if any(noise in text for noise in NOISE):
            continue
        if block.type == "title" and block.heading_level and block.heading_level <= 2 and 2 <= len(text) <= 30:
            result.append(block)
        elif _is_example(text) or _is_definition(text) or block.type in {"formula", "table", "image"}:
            result.append(block)
        elif 8 <= len(text) <= 80 and re.search(r"[？?。]|认识|理解|掌握|观察|计算|实验|练习", text):
            result.append(block)
    return result


def _chapter_for_blocks(blocks: list[TextBlock]) -> dict[str, str]:
    current = ""
    mapping: dict[str, str] = {}
    for block in blocks:
        if block.type == "title" and block.heading_level and block.heading_level <= 2:
            text = block.content.strip()
            if 2 <= len(text) <= 40 and not PAGE_REJECT(text):
                current = text
        mapping[block.block_id] = current
    return mapping


def PAGE_REJECT(text: str) -> bool:
    return "Pages " in text or text.startswith("教材-")


def _point_name(text: str) -> str:
    text = re.sub(r"<!--.*?-->", "教材图片", text)
    text = re.sub(r"\s+", " ", text).strip(" -。，；;:")
    text = re.sub(r"^\d+[\.、)]\s*", "", text)
    return text[:32]


def _is_definition(text: str) -> bool:
    return any(word in text for word in ("叫做", "是指", "定义", "定理", "公式", "性质", "规律"))


def _is_example(text: str) -> bool:
    return any(word in text for word in ("例", "做一做", "练习", "算一算", "说一说", "想一想", "试一试"))


def _teaching_goal(subject: str, name: str) -> str:
    if subject == "数学":
        return f"理解并能运用“{name}”解决典型问题"
    if subject == "语文":
        return f"围绕“{name}”提升阅读、表达与积累能力"
    if subject == "英语":
        return f"掌握“{name}”相关词句并完成交流任务"
    return f"理解“{name}”并能解释相关现象"


def _stable_score(text: str) -> float:
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def _assign_weights(points: list[KnowledgePoint]) -> None:
    if not points:
        return
    chapter_counts = defaultdict(int)
    for point in points:
        chapter_counts[point.chapter] += 1
    raw = []
    for point in points:
        chapter_boost = 1 / max(1, chapter_counts[point.chapter])
        difficulty_boost = {"低": 0.8, "中": 1.0, "中高": 1.2, "高": 1.35}[point.difficulty]
        raw.append((0.6 + point.weakness_score + chapter_boost) * difficulty_boost)
    total = sum(raw)
    for point, value in zip(points, raw):
        point.assessment_weight = round(value / total, 4)
