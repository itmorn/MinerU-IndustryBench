from __future__ import annotations

from collections import defaultdict

from .models import KnowledgePoint, LessonUnit, StudentProfile, TeachingPlan


def build_teaching_plan(
    document_id: str,
    points: list[KnowledgePoint],
    profile: StudentProfile,
    max_units: int = 18,
) -> TeachingPlan:
    by_chapter: dict[str, list[KnowledgePoint]] = defaultdict(list)
    for point in points:
        by_chapter[point.chapter or "综合学习"].append(point)

    units: list[LessonUnit] = []
    for chapter, chapter_points in list(by_chapter.items())[:max_units]:
        weight = sum(point.assessment_weight for point in chapter_points)
        weak_hit = any(topic in " ".join(point.name for point in chapter_points) for topic in profile.weak_topics)
        hours = max(1, min(4, round(1 + len(chapter_points) / 8 + weight * 8 + (1 if weak_hit else 0))))
        focus = sorted(chapter_points, key=lambda item: item.assessment_weight, reverse=True)[:5]
        units.append(
            LessonUnit(
                unit=len(units) + 1,
                chapter=chapter,
                hours=hours,
                goals=[point.teaching_goal for point in focus[:3]],
                focus=[point.name for point in focus],
                activities=_activities(chapter, focus, profile),
                assessment_weight=round(weight, 4),
            )
        )

    return TeachingPlan(
        document_id=document_id,
        class_name=profile.class_name,
        target_level=profile.target_level,
        weekly_hours=profile.weekly_hours,
        weak_topics=profile.weak_topics,
        units=units,
    )


def _activities(chapter: str, points: list[KnowledgePoint], profile: StudentProfile) -> list[str]:
    names = "、".join(point.name for point in points[:3])
    return [
        f"情境导入：围绕“{chapter}”提出真实问题，激活已有经验",
        f"重点讲解：聚焦{names}，结合教材证据分步建模",
        f"分层练习：针对{('、'.join(profile.weak_topics[:2]) or '核心知识')}安排基础题与提升题",
        "课堂反馈：用出口题检查目标达成并记录待补救知识点",
    ]
