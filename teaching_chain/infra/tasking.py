from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def _now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


@dataclass
class TaskEvent:
    ts: str
    stage: str
    status: str
    message: str


@dataclass
class TaskState:
    task_id: str
    status: str
    input_path: str
    output_dir: str
    current_stage: str = "created"
    started_at: str = field(default_factory=_now)
    finished_at: str | None = None
    error: str | None = None
    events: list[TaskEvent] = field(default_factory=list)
    result: dict[str, Any] = field(default_factory=dict)


class TaskRecorder:
    def __init__(self, output_dir: Path, input_path: Path, task_id: str | None = None) -> None:
        self.output_dir = output_dir
        self.state = TaskState(
            task_id=task_id or _new_task_id(input_path),
            status="running",
            input_path=str(input_path),
            output_dir=str(output_dir),
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.event("created", "running", "任务已创建")

    @property
    def state_path(self) -> Path:
        return self.output_dir / "task_state.json"

    def event(self, stage: str, status: str, message: str) -> None:
        self.state.current_stage = stage
        self.state.status = status
        self.state.events.append(TaskEvent(_now(), stage, status, message))
        self.flush()

    def complete(self, result: dict[str, Any]) -> None:
        self.state.status = "completed"
        self.state.current_stage = "completed"
        self.state.finished_at = _now()
        self.state.result = result
        self.event("completed", "completed", "任务完成")

    def fail(self, error: Exception) -> None:
        self.state.status = "failed"
        self.state.current_stage = "failed"
        self.state.finished_at = _now()
        self.state.error = str(error)
        self.event("failed", "failed", str(error))

    def flush(self) -> None:
        self.state_path.write_text(
            json.dumps(_asdict(self.state), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def load_task_state(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _new_task_id(input_path: Path) -> str:
    safe = input_path.stem[:24].replace(" ", "_")
    return f"{time.strftime('%Y%m%d%H%M%S')}-{safe}-{uuid.uuid4().hex[:8]}"


def _asdict(value: Any) -> Any:
    if hasattr(value, "__dataclass_fields__"):
        return {key: _asdict(getattr(value, key)) for key in value.__dataclass_fields__}
    if isinstance(value, list):
        return [_asdict(item) for item in value]
    if isinstance(value, dict):
        return {key: _asdict(item) for key, item in value.items()}
    return value
