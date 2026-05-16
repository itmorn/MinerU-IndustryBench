from __future__ import annotations

from pathlib import Path

from mineru_pdf_recognize import MinerUClient


def ensure_markdown(input_path: Path, output_dir: Path) -> Path:
    if input_path.suffix.lower() == ".md":
        return input_path
    if input_path.suffix.lower() != ".pdf":
        raise ValueError(f"unsupported input: {input_path}")

    output_dir.mkdir(parents=True, exist_ok=True)
    md_path = output_dir / f"{input_path.stem}.md"
    if md_path.exists() and md_path.stat().st_size > 0:
        return md_path

    client = MinerUClient()
    result = client.parse_agent_file(input_path, language="ch", page_range="1-")
    md_path.write_text(result.markdown, encoding="utf-8")
    return md_path
