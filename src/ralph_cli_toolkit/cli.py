"""Ralph CLI — command-line interface for task management."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ralph_cli_toolkit.core import TaskManager, TaskPriority, TaskStatus


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="ralph", description="Ralph task management CLI")
    parser.add_argument("--data-dir", type=Path, default=Path(".ralph"), help="Data directory")
    subparsers = parser.add_subparsers(dest="command")

    # add
    add_p = subparsers.add_parser("add", help="Add a new task")
    add_p.add_argument("title", help="Task title")
    add_p.add_argument("-d", "--description", default="")
    add_p.add_argument("-p", "--project", default="")
    add_p.add_argument("--priority", choices=["critical", "high", "medium", "low"], default="medium")
    add_p.add_argument("--depends-on", nargs="*", default=[])
    add_p.add_argument("--tags", nargs="*", default=[])

    # list
    list_p = subparsers.add_parser("list", help="List tasks")
    list_p.add_argument("-s", "--status", choices=[s.value for s in TaskStatus])
    list_p.add_argument("-p", "--project")

    # start
    start_p = subparsers.add_parser("start", help="Start a task")
    start_p.add_argument("task_id")
    start_p.add_argument("assignee")

    # close
    close_p = subparsers.add_parser("close", help="Close a completed task")
    close_p.add_argument("task_id")

    # fail
    fail_p = subparsers.add_parser("fail", help="Mark a task as failed")
    fail_p.add_argument("task_id")
    fail_p.add_argument("-r", "--reason", default="")

    # ready
    ready_p = subparsers.add_parser("ready", help="Mark a task as ready")
    ready_p.add_argument("task_id")

    # events
    subparsers.add_parser("events", help="Show recent events")

    args = parser.parse_args(argv)
    manager = TaskManager(args.data_dir)

    if args.command == "add":
        priority_map = {
            "critical": TaskPriority.CRITICAL,
            "high": TaskPriority.HIGH,
            "medium": TaskPriority.MEDIUM,
            "low": TaskPriority.LOW,
        }
        task = manager.add(
            title=args.title,
            description=args.description,
            project=args.project,
            priority=priority_map[args.priority],
            dependencies=args.depends_on,
            tags=args.tags,
        )
        print(f"Created {task.task_id}: {task.title} [{task.status.value}]")

    elif args.command == "list":
        status = TaskStatus(args.status) if args.status else None
        tasks = manager.list_tasks(status=status, project=args.project)
        if not tasks:
            print("No tasks found.")
            return
        for task in tasks:
            assignee = f" @{task.assignee}" if task.assignee else ""
            print(f"  {task.task_id}  [{task.status.value:8s}]  {task.title}{assignee}")

    elif args.command == "start":
        task = manager.start(args.task_id, args.assignee)
        print(f"Started {task.task_id}: {task.title} -> @{task.assignee}")

    elif args.command == "close":
        task = manager.close(args.task_id)
        print(f"Closed {task.task_id}: {task.title}")

    elif args.command == "fail":
        task = manager.fail(args.task_id, args.reason)
        print(f"Failed {task.task_id}: {task.title} ({args.reason})")

    elif args.command == "ready":
        task = manager.ready(args.task_id)
        print(f"Ready {task.task_id}: {task.title}")

    elif args.command == "events":
        events_file = args.data_dir / "events.jsonl"
        if not events_file.exists():
            print("No events recorded.")
            return
        for line in events_file.read_text().strip().split("\n")[-20:]:
            print(f"  {line}")

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
