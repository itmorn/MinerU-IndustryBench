from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from .infra.repository import TaskRepository
from .infra.tasking import load_task_state
from .services.mineru_ingest import ensure_markdown
from .services.pipeline_service import run_one
from .services.task_queue import TaskQueue

app = FastAPI(title="教学资源重构 API", version="0.2.0")
queue = TaskQueue(workers=2)
repo = TaskRepository(Path("samples/output/system/tasks.db"))


class TaskRequest(BaseModel):
    input_path: str
    output_dir: str = "samples/output/teaching_chain"
    student_files: list[str] = []
    questions: int = 50
    max_kp: int = 120


def auth(x_api_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("TEACHING_CHAIN_API_KEY", "dev-key")
    if x_api_key != expected:
        raise HTTPException(status_code=401, detail="invalid api key")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/tasks", dependencies=[Depends(auth)])
def create_task(request: TaskRequest) -> dict[str, str]:
    task_id = f"task_{uuid.uuid4().hex[:12]}"
    input_path = Path(request.input_path)
    output_root = Path(request.output_dir)
    output_root.mkdir(parents=True, exist_ok=True)

    payload = request.model_dump()
    repo.upsert_task(task_id, "queued", str(input_path), str(output_root), payload)

    def _job() -> None:
        try:
            repo.upsert_task(task_id, "running", str(input_path), str(output_root), payload)
            md_path = ensure_markdown(input_path, output_root / "_parsed_markdown")
            result = run_one(
                md_path,
                output_root,
                student_files=[Path(p) for p in request.student_files],
                question_count=request.questions,
                max_knowledge_points=request.max_kp,
                task_id=task_id,
            )
            repo.finish_task(task_id, "completed", result=result)
        except Exception as exc:
            repo.finish_task(task_id, "failed", error=str(exc))
            raise

    queue.submit(task_id, _job)
    return {"task_id": task_id, "status": "queued"}


@app.get("/api/v1/tasks/{task_id}", dependencies=[Depends(auth)])
def get_task(task_id: str) -> dict:
    task = repo.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="task not found")
    return task


@app.get("/api/v1/tasks/{task_id}/outputs", dependencies=[Depends(auth)])
def get_outputs(task_id: str) -> dict:
    task = repo.get_task(task_id)
    if not task or not task.get("result"):
        raise HTTPException(status_code=404, detail="result not ready")
    return {"task_id": task_id, "files": task["result"].get("files", {})}


@app.get("/api/v1/tasks/{task_id}/state", dependencies=[Depends(auth)])
def get_state(task_id: str) -> dict:
    task = repo.get_task(task_id)
    if not task or not task.get("result"):
        return {"task_id": task_id, "status": task["status"] if task else "unknown"}
    state_path = Path(task["result"]["output_dir"]) / "task_state.json"
    if not state_path.exists():
        return {"task_id": task_id, "status": task["status"], "queue_status": queue.status(task_id)}
    return load_task_state(state_path)
