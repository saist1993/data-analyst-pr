"""Validation of agent outputs against tool execution logs.

Detects errors in agent output but does NOT auto-correct them.
Returns detailed error information for orchestrator to handle retries.
"""
import json
from typing import Optional
from src.core.models import AnalysisResult, ValidationResult, ValidationError
from src.core.tool_logger import get_tool_logs, get_sql_executions


def _data_matches(agent_data: list[dict], tool_data: list[dict], tolerance: float = 0.01) -> bool:
    """Check if agent data matches tool data (with tolerance for floating point).

    Args:
        agent_data: Data from agent's final JSON
        tool_data: Data from tool execution log
        tolerance: Tolerance for floating point comparison

    Returns:
        True if data matches (or is close enough)
    """
    if not agent_data and not tool_data:
        return True

    if not agent_data or not tool_data:
        return False

    # Check row count first (quick check)
    if len(agent_data) != len(tool_data):
        return False

    # Check each row
    for agent_row, tool_row in zip(agent_data, tool_data):
        if set(agent_row.keys()) != set(tool_row.keys()):
            return False

        for key in agent_row.keys():
            agent_val = agent_row[key]
            tool_val = tool_row[key]

            # Exact match for strings, nulls, etc.
            if agent_val == tool_val:
                continue

            # Numeric comparison with tolerance
            try:
                if abs(float(agent_val) - float(tool_val)) <= tolerance:
                    continue
            except (ValueError, TypeError):
                pass

            # Values don't match
            return False

    return True


def _find_matching_query(agent_data: list[dict], sql_logs: list[dict]) -> Optional[dict]:
    """Find which SQL execution produced the agent's data.

    Args:
        agent_data: Data field from agent's AnalysisResult
        sql_logs: List of SQL execution logs

    Returns:
        Matching SQL log entry or None
    """
    if not agent_data:
        return None

    # Check each SQL execution in order (most recent first)
    for log in reversed(sql_logs):
        tool_data = log["outputs"].get("data", [])
        if _data_matches(agent_data, tool_data):
            return log

    return None


def _format_data_sample(data: list[dict], max_rows: int = 3) -> str:
    """Format data sample for error messages.

    Args:
        data: Data rows
        max_rows: Maximum rows to include

    Returns:
        Formatted string
    """
    if not data:
        return "[]"

    sample = data[:max_rows]
    result = []
    for row in sample:
        items = [f"{k}={v}" for k, v in list(row.items())[:3]]  # First 3 columns
        result.append(", ".join(items))

    if len(data) > max_rows:
        result.append(f"... ({len(data) - max_rows} more rows)")

    return "\n  ".join(result)


def validate_result(result: AnalysisResult, run_id: str) -> ValidationResult:
    """Validate agent result against tool logs. Detect errors but DON'T auto-fix.

    This function checks:
    1. Data field - matches one of the actual SQL query results
    2. SQL queries list - matches the queries that were actually executed

    NO AUTO-CORRECTION: Returns detailed error list for orchestrator to handle retries.

    Args:
        result: AnalysisResult from agent
        run_id: Run identifier to retrieve logs

    Returns:
        ValidationResult with error details (if any)
    """
    errors = []

    # Get tool logs
    logs = get_tool_logs(run_id)
    if not logs:
        print(f"Warning: No tool logs found for run_id {run_id}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(
                field="logs",
                expected="Tool execution logs",
                actual="No logs found",
                explanation=f"No tool logs found for run_id {run_id}"
            )]
        )

    sql_logs = get_sql_executions(run_id)
    if not sql_logs:
        print(f"Info: No SQL executions in run {run_id}")
        # No SQL executions is OK if there's no data expected
        if result.data:
            return ValidationResult(
                is_valid=False,
                errors=[ValidationError(
                    field="data",
                    expected="No data (no SQL was executed)",
                    actual=f"{len(result.data)} rows returned",
                    explanation="Agent returned data but no SQL queries were logged"
                )]
            )
        return ValidationResult(is_valid=True, errors=[])

    # Validation 1: Check data field against actual SQL results
    if result.data:
        matching_query = _find_matching_query(result.data, sql_logs)

        if matching_query:
            # Data matches one of the queries - good!
            matched_sql = matching_query["outputs"]["sql_final"]
            print(f"✓ Data field validated - matches query: {matched_sql[:60]}...")
        else:
            # Data doesn't match any query - HALLUCINATION DETECTED
            print(f"✗ Data field mismatch - agent data doesn't match any SQL result")

            # Find expected data (from last query)
            last_query = sql_logs[-1]
            actual_data = last_query["outputs"].get("data", [])

            errors.append(ValidationError(
                field="data",
                expected=f"Data from SQL query:\n  {_format_data_sample(actual_data)}",
                actual=f"Agent returned:\n  {_format_data_sample(result.data)}",
                explanation=(
                    f"Data field doesn't match any SQL query result. "
                    f"Expected data from query: {last_query['outputs']['sql_final'][:80]}... "
                    f"Agent returned {len(result.data)} rows, but actual query returned {len(actual_data)} rows "
                    f"with different values."
                )
            ))

    # validation 2: Check sql_queries list matches actual executions
    if result.sql_queries:
        actual_queries = [log["outputs"]["sql_final"] for log in sql_logs]

        # Normalize whitespace for comparison
        agent_normalized = [" ".join(q.split()) for q in result.sql_queries]
        actual_normalized = [" ".join(q.split()) for q in actual_queries]

        if agent_normalized == actual_normalized:
            print(f"✓ SQL queries list validated - {len(actual_queries)} queries match")
        else:
            print(f"✗ SQL queries list mismatch")
            print(f"  Agent listed {len(result.sql_queries)} queries, actual: {len(actual_queries)}")

            errors.append(ValidationError(
                field="sql_queries",
                expected=f"Actual queries executed ({len(actual_queries)}): {actual_queries}",
                actual=f"Agent reported ({len(result.sql_queries)}): {result.sql_queries}",
                explanation=(
                    f"SQL queries list doesn't match actual executions. "
                    f"Agent reported {len(result.sql_queries)} queries but {len(actual_queries)} were executed."
                )
            ))

    # Return validation result
    if errors:
        print(f"[Validation] {len(errors)} error(s) detected")
        return ValidationResult(is_valid=False, errors=errors)
    else:
        print(f"[Validation] Data checks passed ✓")
        return ValidationResult(is_valid=True, errors=[])


# def get_validation_report(run_id: str) -> dict:
#     """Get a detailed validation report for a run.

#     Useful for debugging and understanding what the agent actually did vs what it reported.

#     Args:
#         run_id: Run identifier

#     Returns:
#         Dictionary with validation details
#     """
#     logs = get_tool_logs(run_id)
#     if not logs:
#         return {"error": "No logs found"}

#     sql_logs = get_sql_executions(run_id)

#     report = {
#         "run_id": run_id,
#         "total_tools": len(logs.get("tools", [])),
#         "sql_executions": len(sql_logs),
#         "queries": [
#             {
#                 "sql": log["outputs"]["sql_final"],
#                 "row_count": log["outputs"].get("row_count", 0),
#                 "corrected": log["outputs"].get("corrected", False),
#                 "timestamp": log["timestamp"]
#             }
#             for log in sql_logs
#         ]
#     }

#     return report
