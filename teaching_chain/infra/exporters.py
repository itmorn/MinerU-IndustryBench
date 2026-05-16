from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook

from ..core.models import Document, KnowledgePoint, QualityIssue, Question, TeachingPlan, to_dict
from ..core.validator import coverage_rows


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(to_dict(data), ensure_ascii=False, indent=2), encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def export_html(path: Path, title: str, sections: dict[str, str]) -> None:
    body = "\n".join(
        f"<section><h2>{escape(name)}</h2><pre>{escape(content)}</pre></section>"
        for name, content in sections.items()
    )
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(title)}</title>
  <style>
    body {{ margin: 0; font-family: "Noto Sans SC", "Microsoft YaHei", sans-serif; color: #17202a; background: #f7f9fc; }}
    header {{ padding: 28px 36px; background: #17324d; color: white; }}
    main {{ max-width: 1120px; margin: 0 auto; padding: 24px; }}
    section {{ background: white; border: 1px solid #dde5ee; border-radius: 8px; padding: 18px; margin-bottom: 16px; }}
    pre {{ white-space: pre-wrap; word-break: break-word; line-height: 1.65; }}
  </style>
</head>
<body><header><h1>{escape(title)}</h1></header><main>{body}</main></body></html>"""
    write_text(path, html)


def export_pdf(path: Path, title: str, lines: list[str]) -> None:
    text = "\\n".join([title, ""] + [_strip_md(line) for line in lines if line.strip()])
    _write_minimal_pdf(path, text[:6000])


def export_coverage_csv(path: Path, points: list[KnowledgePoint], questions: list[Question]) -> None:
    rows = coverage_rows(points, questions)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else [])
        if rows:
            writer.writeheader()
            writer.writerows(rows)


def export_coverage_xlsx(path: Path, points: list[KnowledgePoint], questions: list[Question]) -> None:
    rows = coverage_rows(points, questions)
    wb = Workbook()
    ws = wb.active
    ws.title = "覆盖率分析"
    if rows:
        ws.append(list(rows[0].keys()))
        for row in rows:
            ws.append(list(row.values()))
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def export_docx(path: Path, title: str, markdown_text: str) -> None:
    paragraphs = [title] + [line for line in markdown_text.splitlines() if line.strip()]
    body = "".join(
        f"<w:p><w:r><w:t>{escape(_strip_md(line))}</w:t></w:r></w:p>" for line in paragraphs
    )
    _write_minimal_docx(path, body)


def export_pptx(path: Path, title: str, plan: TeachingPlan) -> None:
    slides = [title] + [f"{unit.chapter}\n" + "\n".join(unit.focus[:4]) for unit in plan.units[:18]]
    _write_minimal_pptx(path, slides)


def write_run_summary(
    path: Path,
    document: Document,
    points: list[KnowledgePoint],
    plan: TeachingPlan,
    questions: list[Question],
    issues: list[QualityIssue],
    files: dict[str, str],
) -> None:
    write_json(
        path,
        {
            "document_id": document.document_id,
            "title": document.title,
            "subject": document.subject,
            "grade": document.grade,
            "knowledge_points": len(points),
            "lesson_units": len(plan.units),
            "questions": len(questions),
            "quality_issues": [to_dict(issue) for issue in issues],
            "files": files,
        },
    )


def _strip_md(line: str) -> str:
    return line.lstrip("#-0123456789. ").replace("**", "")


def _write_minimal_docx(path: Path, body_xml: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", DOCX_CONTENT_TYPES)
        z.writestr("_rels/.rels", DOCX_RELS)
        z.writestr("word/document.xml", DOCX_DOCUMENT.format(body=body_xml))


def _write_minimal_pptx(path: Path, slides: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", PPTX_CONTENT_TYPES.format(overrides="".join(PPTX_OVERRIDE.format(i=i) for i in range(1, len(slides) + 1))))
        z.writestr("_rels/.rels", PPTX_RELS)
        z.writestr("ppt/presentation.xml", PPTX_PRESENTATION.format(ids="".join(PPTX_SLIDE_ID.format(i=i, rid=i) for i in range(1, len(slides) + 1))))
        z.writestr("ppt/_rels/presentation.xml.rels", "".join(PPTX_PRESENTATION_REL.format(i=i) for i in range(1, len(slides) + 1)))
        for i, text in enumerate(slides, start=1):
            z.writestr(f"ppt/slides/slide{i}.xml", PPTX_SLIDE.format(text=escape(text)))


def _write_minimal_pdf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    lines = safe.splitlines()[:90]
    commands = ["BT", "/F1 11 Tf", "50 780 Td"]
    for idx, line in enumerate(lines):
        if idx:
            commands.append("0 -16 Td")
        commands.append(f"({line[:95]}) Tj")
    commands.append("ET")
    stream = "\n".join(commands).encode("utf-8", errors="ignore")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    chunks = [b"%PDF-1.4\n"]
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(sum(len(chunk) for chunk in chunks))
        chunks.append(f"{i} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref_offset = sum(len(chunk) for chunk in chunks)
    xref = [b"xref\n0 6\n", b"0000000000 65535 f \n"]
    xref.extend(f"{offset:010d} 00000 n \n".encode("ascii") for offset in offsets[1:])
    trailer = f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    path.write_bytes(b"".join(chunks + xref + [trailer]))


DOCX_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>"""
DOCX_RELS = """<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>"""
DOCX_DOCUMENT = """<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>"""
PPTX_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>{overrides}</Types>"""
PPTX_OVERRIDE = """<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>"""
PPTX_RELS = """<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/></Relationships>"""
PPTX_PRESENTATION = """<?xml version="1.0" encoding="UTF-8"?><p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst>{ids}</p:sldIdLst></p:presentation>"""
PPTX_SLIDE_ID = """<p:sldId id="{i}" r:id="rId{rid}"/>"""
PPTX_PRESENTATION_REL = """<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml" xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>"""
PPTX_SLIDE = """<?xml version="1.0" encoding="UTF-8"?><p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:cSld><p:spTree><p:sp><p:txBody><a:bodyPr/><a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>"""
