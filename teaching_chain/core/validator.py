from __future__ import annotations

from collections import Counter

from .models import KnowledgePoint, QualityIssue, Question


def validate_outputs(points: list[KnowledgePoint], questions: list[Question]) -> list[QualityIssue]:
    issues: list[QualityIssue] = []
    covered = {question.kp_id for question in questions}
    important = {point.kp_id for point in points if point.assessment_weight >= 0.012}
    important_covered = important & covered

    if points and len(covered) / len(points) < 0.35:
        issues.append(QualityIssue("LOW_TOTAL_COVERAGE", "warning", "题目覆盖的知识点比例偏低", "question_bank"))
    if important and len(important_covered) / len(important) < 0.8:
        issues.append(QualityIssue("LOW_IMPORTANT_COVERAGE", "error", "重点知识点覆盖率不足 80%", "question_bank"))

    type_counts = Counter(question.type for question in questions)
    if len(type_counts) < 3:
        issues.append(QualityIssue("QUESTION_TYPE_IMBALANCE", "warning", "题型种类不足", "question_bank"))

    duplicate_stems = [stem for stem, count in Counter(q.stem for q in questions).items() if count > 1]
    for stem in duplicate_stems[:5]:
        issues.append(QualityIssue("DUPLICATE_QUESTION", "warning", "发现重复题干", stem[:40]))

    for point in points:
        if not point.evidence:
            issues.append(QualityIssue("MISSING_EVIDENCE", "error", "知识点缺少原文证据", point.kp_id))
    # 事实一致性/来源一致性轻量校验：题目解析需包含对应知识点名称
    for question in questions:
        if question.knowledge_point not in question.analysis:
            issues.append(QualityIssue("FACT_ALIGNMENT_WEAK", "warning", "解析未显式绑定知识点名称", question.qid))
    # 公式正确性代理校验：涉及“公式”知识点但无公式引用信息
    formula_points = {p.kp_id for p in points if "公式" in p.name or p.related_formulas}
    for question in questions:
        if question.kp_id in formula_points and "公式" not in question.stem and "公式" not in question.analysis:
            issues.append(QualityIssue("FORMULA_CHECK_WEAK", "warning", "公式类知识点题目缺少公式表述", question.qid))

    return issues


def coverage_rows(points: list[KnowledgePoint], questions: list[Question]) -> list[dict[str, object]]:
    question_by_kp = Counter(question.kp_id for question in questions)
    rows: list[dict[str, object]] = []
    for point in points:
        q_count = question_by_kp[point.kp_id]
        rows.append(
            {
                "kp_id": point.kp_id,
                "knowledge_point": point.name,
                "chapter": point.chapter,
                "difficulty": point.difficulty,
                "cognitive_level": point.cognitive_level,
                "assessment_weight": point.assessment_weight,
                "weakness_score": point.weakness_score,
                "question_count": q_count,
                "covered": "是" if q_count else "否",
                "source_ref": point.source_ref,
            }
        )
    return rows
