"""Core task management and event emission engine.

From Post 36: The Ralph CLI started as shell scripts that corrupted at 30 tasks.
This implementation provides atomic file operations and structured event emission.
Every state transition emits a typed event that other agents can consume.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class TaskStatus(Enum):
    """Task lifecycle states: created -> ready -> active -> closed."""
    CREATED = "created"
    READY = "ready"       # All dependencies met, available for pickup
    ACTIVE = "active"     # Being worked on by an agent
    BLOCKED = "blocked"   # Waiting on dependencies
    CLOSED = "closed"     # Completed
    FAILED = "failed"     # Terminated with errors


class TaskPriority(Enum):
    CRITICAL = 0
    HIGH = 1
    MEDIUM = 2
    LOW = 3


class RalphEventType(Enum):
    """Events emitted by task state transitions."""
    TASK_CREATED = "task.created"
    TASK_READY = "task.ready"
    TASK_STARTED = "task.started"
    TASK_BLOCKED = "task.blocked"
    TASK_CLOSED = "task.closed"
    TASK_FAILED = "task.failed"
    DEPENDENCY_MET = "dependency.met"


@dataclass(frozen=True)
class RalphEvent:
    """Structured event emitted on every task state transition."""
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    event_type: RalphEventType = RalphEventType.TASK_CREATED
    task_id: str = ""
    timestamp: float = field(default_factory=time.time)
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "task_id": self.task_id,
            "timestamp": self.timestamp,
            "payload": self.payload,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict())


@dataclass
class Task:
    """A single task in the Ralph task system."""
    task_id: str = field(default_factory=lambda: f"task-{uuid.uuid4().hex[:6]}")
    title: str = ""
    description: str = ""
    status: TaskStatus = TaskStatus.CREATED
    priority: TaskPriority = TaskPriority.MEDIUM
    project: str = ""
    assignee: str | None = None
    dependencies: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    closed_at: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "title": self.title,
            "description": self.description,
            "status": self.status.value,
            "priority": self.priority.value,
            "project": self.project,
            "assignee": self.assignee,
            "dependencies": self.dependencies,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "closed_at": self.closed_at,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Task:
        return cls(
            task_id=data["task_id"],
            title=data.get("title", ""),
            description=data.get("description", ""),
            status=TaskStatus(data.get("status", "created")),
            priority=TaskPriority(data.get("priority", 2)),
            project=data.get("project", ""),
            assignee=data.get("assignee"),
            dependencies=data.get("dependencies", []),
            tags=data.get("tags", []),
            created_at=data.get("created_at", time.time()),
            updated_at=data.get("updated_at", time.time()),
            closed_at=data.get("closed_at"),
            metadata=data.get("metadata", {}),
        )


class TaskManager:
    """Atomic task management with event emission.

    All operations are atomic: the task file is written in a single operation,
    and events are emitted only after the write succeeds. This prevents the
    corruption that killed the shell-script approach at 30 tasks.
    """

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._tasks_file = data_dir / "tasks.json"
        self._events_file = data_dir / "events.jsonl"
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._tasks: dict[str, Task] = {}
        self._load()

    def _load(self) -> None:
        if self._tasks_file.exists():
            data = json.loads(self._tasks_file.read_text())
            for task_data in data.get("tasks", []):
                task = Task.from_dict(task_data)
                self._tasks[task.task_id] = task

    def _save(self) -> None:
        """Atomic save: write to temp file, then rename."""
        data = {"tasks": [t.to_dict() for t in self._tasks.values()]}
        tmp_file = self._tasks_file.with_suffix(".tmp")
        tmp_file.write_text(json.dumps(data, indent=2))
        tmp_file.rename(self._tasks_file)

    def _emit(self, event: RalphEvent) -> None:
        with open(self._events_file, "a") as f:
            f.write(event.to_json() + "\n")

    # MARK: - Task Operations

    def add(
        self,
        title: str,
        description: str = "",
        project: str = "",
        priority: TaskPriority = TaskPriority.MEDIUM,
        dependencies: list[str] | None = None,
        tags: list[str] | None = None,
    ) -> Task:
        """Create a new task. Emits task.created event."""
        task = Task(
            title=title,
            description=description,
            project=project,
            priority=priority,
            dependencies=dependencies or [],
            tags=tags or [],
        )
        self._tasks[task.task_id] = task
        self._save()
        self._emit(RalphEvent(
            event_type=RalphEventType.TASK_CREATED,
            task_id=task.task_id,
            payload={"title": title, "project": project},
        ))

        # Auto-promote to ready if no dependencies
        if not task.dependencies:
            self.ready(task.task_id)

        return task

    def ready(self, task_id: str) -> Task:
        """Mark a task as ready for pickup. Emits task.ready event."""
        task = self._get(task_id)
        task.status = TaskStatus.READY
        task.updated_at = time.time()
        self._save()
        self._emit(RalphEvent(
            event_type=RalphEventType.TASK_READY,
            task_id=task_id,
            payload={"title": task.title},
        ))
        return task

    def start(self, task_id: str, assignee: str) -> Task:
        """Assign and start a task. Emits task.started event."""
        task = self._get(task_id)
        if task.status not in (TaskStatus.READY, TaskStatus.CREATED):
            raise ValueError(f"Task {task_id} is {task.status.value}, cannot start")
        task.status = TaskStatus.ACTIVE
        task.assignee = assignee
        task.updated_at = time.time()
        self._save()
        self._emit(RalphEvent(
            event_type=RalphEventType.TASK_STARTED,
            task_id=task_id,
            payload={"assignee": assignee, "title": task.title},
        ))
        return task

    def close(self, task_id: str) -> Task:
        """Close a completed task. Emits task.closed event.

        Also checks if closing this task unblocks any dependent tasks.
        """
        task = self._get(task_id)
        task.status = TaskStatus.CLOSED
        task.closed_at = time.time()
        task.updated_at = time.time()
        self._save()
        self._emit(RalphEvent(
            event_type=RalphEventType.TASK_CLOSED,
            task_id=task_id,
            payload={"title": task.title, "assignee": task.assignee},
        ))

        # Check for unblocked tasks
        self._check_unblocked(task_id)
        return task

    def fail(self, task_id: str, reason: str = "") -> Task:
        """Mark a task as failed. Emits task.failed event."""
        task = self._get(task_id)
        task.status = TaskStatus.FAILED
        task.updated_at = time.time()
        task.metadata["failure_reason"] = reason
        self._save()
        self._emit(RalphEvent(
            event_type=RalphEventType.TASK_FAILED,
            task_id=task_id,
            payload={"title": task.title, "reason": reason},
        ))
        return task

    def get(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)

    def list_tasks(
        self,
        status: TaskStatus | None = None,
        project: str | None = None,
    ) -> list[Task]:
        """List tasks filtered by status and/or project."""
        tasks = list(self._tasks.values())
        if status is not None:
            tasks = [t for t in tasks if t.status == status]
        if project is not None:
            tasks = [t for t in tasks if t.project == project]
        return sorted(tasks, key=lambda t: (t.priority.value, t.created_at))

    def _get(self, task_id: str) -> Task:
        task = self._tasks.get(task_id)
        if task is None:
            raise KeyError(f"Task not found: {task_id}")
        return task

    def _check_unblocked(self, closed_task_id: str) -> None:
        """Check if closing a task unblocks any dependent tasks."""
        closed_ids = {
            t.task_id
            for t in self._tasks.values()
            if t.status == TaskStatus.CLOSED
        }
        for task in self._tasks.values():
            if task.status == TaskStatus.BLOCKED:
                if all(dep in closed_ids for dep in task.dependencies):
                    self.ready(task.task_id)
                    self._emit(RalphEvent(
                        event_type=RalphEventType.DEPENDENCY_MET,
                        task_id=task.task_id,
                        payload={
                            "title": task.title,
                            "unblocked_by": closed_task_id,
                        },
                    ))
