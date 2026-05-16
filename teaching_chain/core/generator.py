from __future__ import annotations

from .models import KnowledgePoint, Question, TeachingPlan


QUESTION_TYPES = ["选择题", "填空题", "判断题", "解答题"]


def generate_questions(points: list[KnowledgePoint], count: int = 50) -> list[Question]:
    selected = sorted(points, key=lambda item: item.assessment_weight, reverse=True)[:count]
    questions: list[Question] = []
    for idx, point in enumerate(selected, start=1):
        qtype = QUESTION_TYPES[(idx - 1) % len(QUESTION_TYPES)]
        score = 2 if qtype in {"选择题", "填空题", "判断题"} else 6
        questions.append(
            Question(
                qid=f"Q-{idx:04d}",
                kp_id=point.kp_id,
                knowledge_point=point.name,
                chapter=point.chapter,
                type=qtype,
                difficulty=point.difficulty,
                score=score,
                stem=_stem(qtype, point),
                answer=_answer(qtype, point),
                analysis=f"本题考查 {point.name}，来源证据：{point.evidence[:80]}",
            )
        )
    return questions


def render_lesson_plan(plan: TeachingPlan) -> str:
    lines = [f"# {plan.document_id} 教案", "", f"- 班级：{plan.class_name}", f"- 目标层级：{plan.target_level}", ""]
    for unit in plan.units:
        lines.extend(
            [
                f"## 第{unit.unit}课时组：{unit.chapter}",
                f"- 建议课时：{unit.hours}",
                f"- 测评权重：{unit.assessment_weight:.2%}",
                "- 教学目标：",
            ]
        )
        lines.extend(f"  - {goal}" for goal in unit.goals)
        lines.append("- 教学活动：")
        lines.extend(f"  - {activity}" for activity in unit.activities)
        lines.append("- 课堂评价：完成 1 道基础题、1 道应用题，并口头说明解题依据。")
        lines.append("")
    return "\n".join(lines)


def render_ppt_script(plan: TeachingPlan) -> str:
    lines = [f"# {plan.document_id} 课件脚本", ""]
    for unit in plan.units:
        lines.extend(
            [
                f"## Slide {unit.unit * 3 - 2}: {unit.chapter}",
                "呈现本节问题情境、学习目标与教材来源。",
                f"## Slide {unit.unit * 3 - 1}: 重点突破",
                " / ".join(unit.focus[:4]),
                f"## Slide {unit.unit * 3}: 课堂练习与反馈",
                "基础练习、提升练习、出口题、课后任务。",
                "",
            ]
        )
    return "\n".join(lines)


def render_question_bank(questions: list[Question]) -> str:
    lines = ["# 测练题库", ""]
    for question in questions:
        lines.extend(
            [
                f"## {question.qid} [{question.type}] {question.difficulty} {question.score}分",
                question.stem,
                f"- 知识点：{question.knowledge_point}",
                f"- 答案：{question.answer}",
                f"- 解析：{question.analysis}",
                "",
            ]
        )
    return "\n".join(lines)


def render_answer_key(questions: list[Question]) -> str:
    lines = ["# 答案与解析", ""]
    for question in questions:
        lines.extend(
            [
                f"## {question.qid}",
                f"- 题型：{question.type}",
                f"- 知识点：{question.knowledge_point}",
                f"- 答案：{question.answer}",
                f"- 解析：{question.analysis}",
                "",
            ]
        )
    return "\n".join(lines)


def render_teacher_script(plan: TeachingPlan) -> str:
    lines = [f"# {plan.document_id} 教师讲解稿", ""]
    for unit in plan.units:
        lines.extend(
            [
                f"## 第{unit.unit}课时：{unit.chapter}",
                "开场：回顾上节核心结论，明确本课目标。",
                f"主讲：围绕{'、'.join(unit.focus[:3])}进行分步讲解，并结合教材证据。",
                "互动：设置 2 次提问与 1 次同伴讨论，聚焦易错点和迁移应用。",
                "收束：用出口题快速诊断掌握度，布置分层作业。",
                "",
            ]
        )
    return "\n".join(lines)


def render_blackboard_design(plan: TeachingPlan) -> str:
    lines = [f"# {plan.document_id} 板书设计", ""]
    for unit in plan.units:
        lines.extend(
            [
                f"## 第{unit.unit}课时：{unit.chapter}",
                "- 板块A：学习目标与关键术语",
                f"- 板块B：核心知识链路（{' → '.join(unit.focus[:3]) or '核心知识'}）",
                "- 板块C：例题步骤与易错提醒",
                "- 板块D：课堂小结与课后任务",
                "",
            ]
        )
    return "\n".join(lines)


def _stem(qtype: str, point: KnowledgePoint) -> str:
    if qtype == "选择题":
        return f"关于“{point.name}”，下列说法最符合教材内容的是哪一项？A. 正确理解 B. 无关描述 C. 相反结论 D. 信息不足"
    if qtype == "填空题":
        return f"请根据教材内容补全：学习“{point.name}”时，应重点关注____。"
    if qtype == "判断题":
        return f"判断：掌握“{point.name}”只需要记忆结论，不需要结合具体情境。"
    return f"结合教材证据，说明“{point.name}”的核心方法，并设计一个应用步骤。"


def _answer(qtype: str, point: KnowledgePoint) -> str:
    if qtype == "选择题":
        return "A"
    if qtype == "填空题":
        return point.teaching_goal
    if qtype == "判断题":
        return "错误"
    return f"围绕“{point.name}”说明概念、依据和应用步骤，答案需与教材证据一致。"
