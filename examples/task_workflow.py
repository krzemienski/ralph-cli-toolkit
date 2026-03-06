"""Example: Complete task lifecycle with the Ralph CLI toolkit."""

import tempfile
from pathlib import Path

from ralph_cli_toolkit.core import TaskManager, TaskPriority, TaskStatus


def main() -> None:
    # Create a temporary data directory
    data_dir = Path(tempfile.mkdtemp()) / ".ralph"

    manager = TaskManager(data_dir)

    # Add tasks
    auth_task = manager.add(
        title="Implement OAuth2 authentication",
        project="ios-app",
        priority=TaskPriority.HIGH,
        tags=["auth", "security"],
    )
    print(f"Created: {auth_task.task_id} [{auth_task.status.value}]")

    profile_task = manager.add(
        title="Build user profile screen",
        project="ios-app",
        priority=TaskPriority.MEDIUM,
        dependencies=[auth_task.task_id],
        tags=["ui"],
    )
    print(f"Created: {profile_task.task_id} [{profile_task.status.value}]")

    # List all tasks
    print("\nAll tasks:")
    for task in manager.list_tasks():
        print(f"  {task.task_id}: {task.title} [{task.status.value}]")

    # Start and close the auth task
    manager.start(auth_task.task_id, assignee="eager-egret")
    print(f"\nStarted: {auth_task.task_id} -> @eager-egret")

    manager.close(auth_task.task_id)
    print(f"Closed: {auth_task.task_id}")

    # Check if profile task is now unblocked
    print("\nReady tasks:")
    for task in manager.list_tasks(status=TaskStatus.READY):
        print(f"  {task.task_id}: {task.title}")

    print(f"\nEvents logged to: {data_dir / 'events.jsonl'}")


if __name__ == "__main__":
    main()
