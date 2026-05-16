from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def to_dict(value: Any) -> Any:
    if hasattr(value, "__dataclass_fields__"):
        return asdict(value)
    if isinstance(value, list):
        return [to_dict(item) for item in value]
    if isinstance(value, dict):
        return {key: to_dict(item) for key, item in value.items()}
    return value


@dataclass
class TextBlock:
    block_id: str
    type: str
    content: str
    page_no: int | None = None
    heading_level: int | None = None
    reading_order: int = 0
    confidence: float = 0.9
    source_ref: str = ""


@dataclass
class Document:
    document_id: str
    title: str
    source_path: str
    subject: str
    grade: str
    publisher: str
    blocks: list[TextBlock] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class KnowledgePoint:
    kp_id: str
    name: str
    chapter: str
    source_file: str
    source_ref: str
    evidence: str
    page_no: int | None
    cognitive_level: str
    difficulty: str
    prerequisite_ids: list[str]
    next_ids: list[str]
    teaching_goal: str
    assessment_weight: float
    weakness_score: float
    related_formulas: list[str] = field(default_factory=list)
    related_figures: list[str] = field(default_factory=list)
    related_examples: list[str] = field(default_factory=list)


@dataclass
class StudentProfile:
    class_name: str = "默认班级"
    target_level: str = "达标"
    weekly_hours: int = 6
    weak_topics: list[str] = field(default_factory=list)
    strengths: list[str] = field(default_factory=list)
    raw_sources: list[str] = field(default_factory=list)


@dataclass
class LessonUnit:
    unit: int
    chapter: str
    hours: int
    goals: list[str]
    focus: list[str]
    activities: list[str]
    assessment_weight: float


@dataclass
class TeachingPlan:
    document_id: str
    class_name: str
    target_level: str
    weekly_hours: int
    weak_topics: list[str]
    units: list[LessonUnit]


@dataclass
class Question:
    qid: str
    kp_id: str
    knowledge_point: str
    chapter: str
    type: str
    difficulty: str
    score: int
    stem: str
    answer: str
    analysis: str


@dataclass
class QualityIssue:
    code: str
    severity: str
    message: str
    target: str


@dataclass
class RunArtifacts:
    output_dir: Path
    document: Document
    knowledge_points: list[KnowledgePoint]
    profile: StudentProfile
    plan: TeachingPlan
    questions: list[Question]
    quality_issues: list[QualityIssue]
    files: dict[str, str]
