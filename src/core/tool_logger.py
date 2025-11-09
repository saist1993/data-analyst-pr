"""Tool execution logging system.

Simple, explicit logging for all tool executions to enable validation and debugging.
Uses contextvars for thread-safe run_id propagation without explicit parameter passing.
"""
import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Any, Optional
from contextvars import ContextVar

# Context variable for current run_id (thread-safe, async-safe)
_current_run_id: ContextVar[Optional[str]] = ContextVar('run_id', default=None)


def generate_run_id() -> str:
    """Generate unique run ID for analysis session.

    Returns:
        UUID-based run identifier
    """
    return f"run_{uuid.uuid4().hex[:12]}"


def set_run_id(run_id: str) -> None:
    """Set the current run_id in context.

    Args:
        run_id: Run identifier to set
    """
    _current_run_id.set(run_id)


def get_run_id() -> Optional[str]:
    """Get the current run_id from context.

    Returns:
        Current run_id or None if not set
    """
    return _current_run_id.get()


def log_tool_execution(
    tool_name: str,
    inputs: dict[str, Any],
    outputs: dict[str, Any],
    run_id: Optional[str] = None
) -> None:
    """Log tool execution to JSON file.

    Args:
        tool_name: Name of the tool executed
        inputs: Input parameters to the tool
        outputs: Output/results from the tool
        run_id: Optional run_id (uses context if not provided)
    """
    # Get run_id from context if not provided
    if run_id is None:
        run_id = get_run_id()

    if run_id is None:
        print("Warning: log_tool_execution called without run_id in context")
        return

    # Ensure logs directory exists
    logs_dir = Path("logs/runs")
    logs_dir.mkdir(parents=True, exist_ok=True)

    # Log file path
    log_file = logs_dir / f"{run_id}.json"

    # Load existing logs or create new
    if log_file.exists():
        with open(log_file, 'r') as f:
            log_data = json.load(f)
    else:
        log_data = {
            "run_id": run_id,
            "started_at": datetime.now().isoformat(),
            "tools": []
        }

    # Add new tool execution
    log_entry = {
        "tool_name": tool_name,
        "timestamp": datetime.now().isoformat(),
        "inputs": inputs,
        "outputs": outputs
    }
    log_data["tools"].append(log_entry)

    # Update last updated timestamp
    log_data["last_updated"] = datetime.now().isoformat()

    # Save logs
    with open(log_file, 'w') as f:
        json.dump(log_data, f, indent=2, default=str)

    print(f"  [Logged] {tool_name} -> logs/runs/{run_id}.json")


def get_tool_logs(run_id: str) -> Optional[dict]:
    """Retrieve all tool logs for a run.

    Args:
        run_id: Run identifier

    Returns:
        Log data dictionary or None if not found
    """
    log_file = Path(f"logs/runs/{run_id}.json")

    if not log_file.exists():
        return None

    with open(log_file, 'r') as f:
        return json.load(f)


def get_sql_executions(run_id: str) -> list[dict]:
    """Get all SQL tool executions from a run.

    Args:
        run_id: Run identifier

    Returns:
        List of SQL execution log entries
    """
    logs = get_tool_logs(run_id)
    if not logs:
        return []

    return [
        entry for entry in logs.get("tools", [])
        if entry["tool_name"] == "execute_sql_tool"
    ]


def get_plot_executions(run_id: str) -> list[dict]:
    """Get all plot tool executions from a run.

    Args:
        run_id: Run identifier

    Returns:
        List of plot execution log entries
    """
    logs = get_tool_logs(run_id)
    if not logs:
        return []

    return [
        entry for entry in logs.get("tools", [])
        if "plot_" in entry["tool_name"]
    ]
