from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor


class TaskQueue:
    def __init__(self, workers: int = 2) -> None:
        self.executor = ThreadPoolExecutor(max_workers=workers)
        self.jobs: dict[str, Future] = {}

    def submit(self, task_id: str, fn, *args, **kwargs) -> None:
        self.jobs[task_id] = self.executor.submit(fn, *args, **kwargs)

    def status(self, task_id: str) -> str:
        fut = self.jobs.get(task_id)
        if not fut:
            return "unknown"
        if fut.running():
            return "running"
        if not fut.done():
            return "queued"
        if fut.exception() is not None:
            return "failed"
        return "completed"
