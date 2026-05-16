from __future__ import annotations

from .models import Document, KnowledgePoint, QualityIssue, Question, TeachingPlan


def build_review_checklist(
    document: Document,
    points: list[KnowledgePoint],
    plan: TeachingPlan,
    questions: list[Question],
    issues: list[QualityIssue],
) -> list[dict[str, object]]:
    important = [point for point in points if point.assessment_weight >= 0.012]
    uncovered = _uncovered(points, questions)
    return [
        _item("教材解析复核", "确认标题、页码、公式、图表和跨页内容是否被正确保留", len(document.blocks) > 0),
        _item("知识点矩阵复核", "抽查重点知识点是否绑定来源页码、原文证据和章节", len(points) >= 20),
        _item("重点覆盖复核", f"重点知识点数量 {len(important)}，未覆盖数量 {len(uncovered)}", len(uncovered) == 0),
        _item("教案复核", f"课程单元数量 {len(plan.units)}，检查课时与教学目标是否合理", len(plan.units) > 0),
        _item("题目复核", f"题目数量 {len(questions)}，检查题干、答案、解析是否一致", len(questions) >= 30),
        _item("质量问题处理", f"自动校验问题数量 {len(issues)}", not any(issue.severity == "error" for issue in issues)),
        _item("导出文件复核", "确认 DOCX/PPTX/XLSX/JSON 等成果可打开、可编辑、可追溯", True),
    ]


def _uncovered(points: list[KnowledgePoint], questions: list[Question]) -> list[str]:
    covered = {question.kp_id for question in questions}
    return [point.kp_id for point in points if point.assessment_weight >= 0.012 and point.kp_id not in covered]


def _item(name: str, description: str, passed: bool) -> dict[str, object]:
    return {
        "name": name,
        "description": description,
        "status": "passed" if passed else "needs_review",
        "owner": "teacher_or_reviewer",
    }
