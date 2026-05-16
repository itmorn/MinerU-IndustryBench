from __future__ import annotations

import time
from pathlib import Path

from ..core.generator import (
    generate_questions,
    render_answer_key,
    render_blackboard_design,
    render_lesson_plan,
    render_ppt_script,
    render_question_bank,
    render_teacher_script,
)
from ..core.knowledge import build_knowledge_matrix
from ..core.markdown_parser import parse_markdown
from ..core.planner import build_teaching_plan
from ..core.review import build_review_checklist
from ..core.student_profile import load_student_profile
from ..core.validator import validate_outputs
from ..core.vector_index import build_vector_index
from ..infra.exporters import export_coverage_csv, export_coverage_xlsx, export_docx, export_html, export_pdf, export_pptx, write_json, write_run_summary, write_text
from ..infra.tasking import TaskRecorder
from ..templates import load_template


def run_one(markdown_path: Path, output_root: Path, student_files: list[Path] | None = None, question_count: int = 50, max_knowledge_points: int = 120, task_id: str | None = None):
    started = time.monotonic()
    output_dir = output_root / markdown_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)
    recorder = TaskRecorder(output_dir, markdown_path, task_id=task_id)
    document = parse_markdown(markdown_path)
    profile = load_student_profile(student_files, document.subject)
    points = build_knowledge_matrix(document, max_points=max_knowledge_points)
    plan = build_teaching_plan(document.document_id, points, profile)
    template = load_template()
    questions = generate_questions(points, count=question_count)
    lesson_plan = render_lesson_plan(plan)
    ppt_script = render_ppt_script(plan)
    question_bank = render_question_bank(questions)
    teacher_script = render_teacher_script(plan)
    blackboard_design = render_blackboard_design(plan)
    issues = validate_outputs(points, questions)
    review_checklist = build_review_checklist(document, points, plan, questions, issues)
    vector_index = build_vector_index(points)

    files = {
        "docjson": str(output_dir / "docjson.json"),
        "knowledge_matrix": str(output_dir / "knowledge_matrix.json"),
        "course_outline": str(output_dir / "course_outline.json"),
        "lesson_plan_md": str(output_dir / "lesson_plan.md"),
        "ppt_script_md": str(output_dir / "ppt_script.md"),
        "question_bank_md": str(output_dir / "question_bank.md"),
        "question_bank_json": str(output_dir / "question_bank.json"),
        "teacher_script_md": str(output_dir / "teacher_script.md"),
        "blackboard_design_md": str(output_dir / "blackboard_design.md"),
        "lesson_plan_docx": str(output_dir / "lesson_plan.docx"),
        "homework_docx": str(output_dir / "homework.docx"),
        "exam_docx": str(output_dir / "exam.docx"),
        "answer_key_docx": str(output_dir / "answer_key.docx"),
        "teacher_script_docx": str(output_dir / "teacher_script.docx"),
        "blackboard_design_docx": str(output_dir / "blackboard_design.docx"),
        "lesson_plan_pdf": str(output_dir / "lesson_plan.pdf"),
        "homework_pdf": str(output_dir / "homework.pdf"),
        "exam_pdf": str(output_dir / "exam.pdf"),
        "answer_key_pdf": str(output_dir / "answer_key.pdf"),
        "teacher_script_pdf": str(output_dir / "teacher_script.pdf"),
        "blackboard_design_pdf": str(output_dir / "blackboard_design.pdf"),
        "coverage_csv": str(output_dir / "coverage_report.csv"),
        "coverage_xlsx": str(output_dir / "coverage_report.xlsx"),
        "pptx": str(output_dir / "courseware.pptx"),
        "quality_report": str(output_dir / "quality_report.json"),
        "review_checklist": str(output_dir / "review_checklist.json"),
        "vector_index": str(output_dir / "knowledge_vector_index.json"),
        "template_config": str(output_dir / "template_config.json"),
        "summary_html": str(output_dir / "resource_package.html"),
        "run_summary": str(output_dir / "run_summary.json"),
    }

    write_json(Path(files["docjson"]), document)
    write_json(Path(files["knowledge_matrix"]), points)
    write_json(Path(files["course_outline"]), plan)
    write_text(Path(files["lesson_plan_md"]), lesson_plan)
    write_text(Path(files["ppt_script_md"]), ppt_script)
    write_text(Path(files["question_bank_md"]), question_bank)
    write_json(Path(files["question_bank_json"]), questions)
    write_text(Path(files["teacher_script_md"]), teacher_script)
    write_text(Path(files["blackboard_design_md"]), blackboard_design)
    answer_key = render_answer_key(questions)
    write_json(Path(files["quality_report"]), issues)
    write_json(Path(files["review_checklist"]), review_checklist)
    write_json(Path(files["vector_index"]), vector_index)
    write_json(Path(files["template_config"]), template)
    export_docx(Path(files["lesson_plan_docx"]), f"{document.title} 教案", lesson_plan)
    export_docx(Path(files["homework_docx"]), f"{document.title} 作业", question_bank)
    export_docx(Path(files["exam_docx"]), f"{document.title} 试卷", question_bank)
    export_docx(Path(files["answer_key_docx"]), f"{document.title} 答案", answer_key)
    export_docx(Path(files["teacher_script_docx"]), f"{document.title} 教师讲解稿", teacher_script)
    export_docx(Path(files["blackboard_design_docx"]), f"{document.title} 板书设计", blackboard_design)
    export_pdf(Path(files["lesson_plan_pdf"]), "教案", lesson_plan.splitlines())
    export_pdf(Path(files["homework_pdf"]), "作业", question_bank.splitlines())
    export_pdf(Path(files["exam_pdf"]), "试卷", question_bank.splitlines())
    export_pdf(Path(files["answer_key_pdf"]), "答案", answer_key.splitlines())
    export_pdf(Path(files["teacher_script_pdf"]), "教师讲解稿", teacher_script.splitlines())
    export_pdf(Path(files["blackboard_design_pdf"]), "板书设计", blackboard_design.splitlines())
    export_coverage_csv(Path(files["coverage_csv"]), points, questions)
    export_coverage_xlsx(Path(files["coverage_xlsx"]), points, questions)
    export_pptx(Path(files["pptx"]), f"{document.title} 课件", plan)
    export_html(Path(files["summary_html"]), f"{document.title} 资源包", {"教案": lesson_plan, "讲解稿": teacher_script, "板书": blackboard_design})

    files["elapsed_seconds"] = f"{time.monotonic() - started:.2f}"
    write_run_summary(Path(files["run_summary"]), document, points, plan, questions, issues, files)
    recorder.complete({"document_id": document.document_id, "files": files})
    return {"document_id": document.document_id, "output_dir": str(output_dir), "files": files}
