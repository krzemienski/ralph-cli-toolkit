# Ralph CLI Toolkit

CLI toolkit for the Ralph orchestrator — atomic task management and structured event emission for AI agent coordination.

## Quick Start

```bash
pip install -e .
ralph add "Implement OAuth2 authentication" --project ios-app --priority high
ralph list
ralph start task-abc123 eager-egret
ralph close task-abc123
```

## Architecture

Every task state transition is atomic (write-to-temp, rename) and emits a typed event. This prevents the corruption that killed the shell-script approach at 30 tasks.

Task lifecycle: `created` -> `ready` -> `active` -> `closed`

Closing a task automatically checks for unblocked dependent tasks.

## Usage

```python
from ralph_cli_toolkit import TaskManager, TaskPriority

manager = TaskManager(Path(".ralph"))

task = manager.add(
    title="Build login screen",
    project="ios-app",
    priority=TaskPriority.HIGH,
    dependencies=["task-auth"],
)

manager.start(task.task_id, assignee="eager-egret")
manager.close(task.task_id)  # Auto-unblocks dependents
```

## Files

| File | Description |
|------|-------------|
| `core.py` | Task, TaskManager, RalphEvent, atomic persistence |
| `cli.py` | Command-line interface |

Part of the [Agentic Development](https://github.com/krzemienski/agentic-development-guide) blog series — Post 36.
