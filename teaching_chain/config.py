from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class SubjectConfig:
    subject: str
    cognitive_levels: list[str]
    difficulties: list[str]
    question_types: list[str]
    default_weak_topics: list[str]
    assessment_policy: dict[str, float] = field(default_factory=dict)


DEFAULT_CONFIGS = {
    "数学": SubjectConfig(
        subject="数学",
        cognitive_levels=["识记", "理解", "应用", "分析", "探究"],
        difficulties=["低", "中", "中高", "高"],
        question_types=["选择题", "填空题", "判断题", "解答题"],
        default_weak_topics=["计算", "应用题", "图形与空间"],
        assessment_policy={"weakness": 0.45, "difficulty": 0.35, "chapter_balance": 0.20},
    ),
    "语文": SubjectConfig(
        subject="语文",
        cognitive_levels=["识记", "理解", "赏析", "表达", "迁移"],
        difficulties=["低", "中", "中高", "高"],
        question_types=["选择题", "填空题", "阅读题", "表达题"],
        default_weak_topics=["阅读理解", "写作表达", "字词积累"],
        assessment_policy={"weakness": 0.40, "difficulty": 0.25, "chapter_balance": 0.35},
    ),
    "英语": SubjectConfig(
        subject="英语",
        cognitive_levels=["识记", "理解", "运用", "交流", "迁移"],
        difficulties=["低", "中", "中高", "高"],
        question_types=["选择题", "填空题", "阅读题", "写作题"],
        default_weak_topics=["词汇", "句型", "阅读理解"],
        assessment_policy={"weakness": 0.42, "difficulty": 0.28, "chapter_balance": 0.30},
    ),
    "科学": SubjectConfig(
        subject="科学",
        cognitive_levels=["识记", "理解", "实验", "解释", "探究"],
        difficulties=["低", "中", "中高", "高"],
        question_types=["选择题", "填空题", "实验题", "探究题"],
        default_weak_topics=["实验探究", "概念理解", "现象解释"],
        assessment_policy={"weakness": 0.38, "difficulty": 0.32, "chapter_balance": 0.30},
    ),
}


def load_subject_config(subject: str, config_path: Path | None = None) -> SubjectConfig:
    if config_path and config_path.exists():
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        merged = {**_asdict(DEFAULT_CONFIGS.get(subject, DEFAULT_CONFIGS["数学"])), **raw.get(subject, {})}
        return SubjectConfig(**merged)
    return DEFAULT_CONFIGS.get(subject, DEFAULT_CONFIGS["数学"])


def write_default_configs(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {subject: _asdict(config) for subject, config in DEFAULT_CONFIGS.items()}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _asdict(config: SubjectConfig) -> dict[str, Any]:
    return {
        "subject": config.subject,
        "cognitive_levels": config.cognitive_levels,
        "difficulties": config.difficulties,
        "question_types": config.question_types,
        "default_weak_topics": config.default_weak_topics,
        "assessment_policy": config.assessment_policy,
    }
