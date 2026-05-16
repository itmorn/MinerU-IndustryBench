from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class TaskRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                create table if not exists tasks (
                  task_id text primary key,
                  status text not null,
                  input_path text,
                  output_dir text,
                  payload text,
                  result text,
                  error text,
                  created_at datetime default current_timestamp,
                  updated_at datetime default current_timestamp
                )
                """
            )

    def upsert_task(self, task_id: str, status: str, input_path: str, output_dir: str, payload: dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                insert into tasks(task_id, status, input_path, output_dir, payload, updated_at)
                values(?, ?, ?, ?, ?, current_timestamp)
                on conflict(task_id) do update set
                  status=excluded.status,
                  input_path=excluded.input_path,
                  output_dir=excluded.output_dir,
                  payload=excluded.payload,
                  updated_at=current_timestamp
                """,
                (task_id, status, input_path, output_dir, json.dumps(payload, ensure_ascii=False)),
            )

    def finish_task(self, task_id: str, status: str, result: dict[str, Any] | None = None, error: str | None = None) -> None:
        with self._conn() as conn:
            conn.execute(
                "update tasks set status=?, result=?, error=?, updated_at=current_timestamp where task_id=?",
                (status, json.dumps(result, ensure_ascii=False) if result else None, error, task_id),
            )

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute(
                "select task_id,status,input_path,output_dir,payload,result,error,created_at,updated_at from tasks where task_id=?",
                (task_id,),
            ).fetchone()
        if not row:
            return None
        keys = ["task_id", "status", "input_path", "output_dir", "payload", "result", "error", "created_at", "updated_at"]
        data = dict(zip(keys, row))
        for field in ("payload", "result"):
            if data[field]:
                data[field] = json.loads(data[field])
        return data
