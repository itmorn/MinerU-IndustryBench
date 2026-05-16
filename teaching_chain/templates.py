from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class TemplateBundle:
    name: str
    teaching_style: str
    ppt_theme: str
    homework_policy: str
    exam_policy: str


DEFAULT_TEMPLATE = TemplateBundle(
    name="standard",
    teaching_style="目标导向、讲练结合、分层反馈",
    ppt_theme="清晰标题、教材证据、关键步骤、课堂反馈",
    homework_policy="基础题 60%，提升题 30%，拓展题 10%",
    exam_policy="覆盖重点知识点，控制题型和难度分布",
)


def load_template(template_dir: Path | None = None, name: str = "standard") -> TemplateBundle:
    if not template_dir:
        return DEFAULT_TEMPLATE
    path = template_dir / f"{name}.txt"
    if not path.exists():
        return DEFAULT_TEMPLATE
    values = {}
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            values[key.strip()] = value.strip()
    return TemplateBundle(
        name=name,
        teaching_style=values.get("teaching_style", DEFAULT_TEMPLATE.teaching_style),
        ppt_theme=values.get("ppt_theme", DEFAULT_TEMPLATE.ppt_theme),
        homework_policy=values.get("homework_policy", DEFAULT_TEMPLATE.homework_policy),
        exam_policy=values.get("exam_policy", DEFAULT_TEMPLATE.exam_policy),
    )


def write_default_template(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(
            [
                f"teaching_style: {DEFAULT_TEMPLATE.teaching_style}",
                f"ppt_theme: {DEFAULT_TEMPLATE.ppt_theme}",
                f"homework_policy: {DEFAULT_TEMPLATE.homework_policy}",
                f"exam_policy: {DEFAULT_TEMPLATE.exam_policy}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
