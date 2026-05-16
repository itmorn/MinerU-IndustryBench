from __future__ import annotations

import argparse
from pathlib import Path

from .services.mineru_ingest import ensure_markdown
from .services.pipeline_service import run_one


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="教材到课堂流水线")
    p.add_argument("--input", type=Path, required=True, help="输入 Markdown 或 PDF")
    p.add_argument("--output-dir", type=Path, default=Path("samples/output/teaching_chain"))
    p.add_argument("--student-dir", type=Path, default=Path("教育赛题/学情分析"))
    p.add_argument("--no-students", action="store_true")
    p.add_argument("--questions", type=int, default=50)
    p.add_argument("--max-kp", type=int, default=120)
    return p.parse_args()


def main() -> None:
    args = parse_args()
    student_files = None if args.no_students else sorted(args.student_dir.glob("*.docx")) if args.student_dir.exists() else None
    md = ensure_markdown(args.input, args.output_dir / "_parsed_markdown")
    artifact = run_one(md, args.output_dir, student_files=student_files, question_count=args.questions, max_knowledge_points=args.max_kp)
    print(f"OK {artifact['document_id']} -> {artifact['output_dir']}")


if __name__ == "__main__":
    main()
