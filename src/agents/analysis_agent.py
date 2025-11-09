"""Data analysis agent.

Uses SQL tools to query databases and answer user questions with data-driven insights.
"""
import json
from typing import Optional
from smolagents import CodeAgent

from src.core.models import AnalysisResult, ValidationError
from src.agents.base import make_llm, get_registry
from src.tools.sql.schema_tool import get_schema_tool
from src.tools.sql.execute_tool import execute_sql_tool
from src.core.tool_logger import generate_run_id, set_run_id, get_tool_logs
from src.agents.agent_prompts import get_analysis_agent_prompt


def run_simple_analysis(
    user_id: str,
    db_id: str,
    question: str,
    schema_summary: str,
    previous_errors: Optional[list[ValidationError]] = None
) -> AnalysisResult:
    """Run analysis using SQL tools.

    Args:
        user_id: User ID (for logging, permissions already checked)
        db_id: Database ID
        question: User's question
        schema_summary: Database schema
        previous_errors: Optional list of validation errors from previous attempt (for retry)

    Returns:
        AnalysisResult with summary, SQL queries, and data for visualization
    """
    # Generate and set run_id for this analysis session
    run_id = generate_run_id()
    set_run_id(run_id)
    print(f"\n[Analysis Run ID: {run_id}]")

    # Build context string (schema_summary now includes full metadata from get_schema)
    context = f"Schema Summary:\n{schema_summary}"

    # Add validation error feedback if this is a retry
    error_feedback = ""
    if previous_errors:
        error_feedback = "\n\n⚠️ PREVIOUS ATTEMPT FAILED VALIDATION - PLEASE FIX THESE ISSUES:\n"
        for i, err in enumerate(previous_errors, 1):
            error_feedback += f"\n{i}. {err.field.upper()} ERROR:\n"
            error_feedback += f"   Problem: {err.explanation}\n"
            error_feedback += f"   Expected: {err.expected}\n"
            error_feedback += f"   You provided: {err.actual}\n"
        error_feedback += "\nPlease carefully review the issues above and ensure your analysis is accurate.\n"
        error_feedback += "Pay special attention to copying data exactly as returned from SQL queries.\n"

    # Get prompt from external file (fixes format specifier issues)
    instructions = get_analysis_agent_prompt(context, error_feedback)

    model = make_llm(temperature=0.0)

    # Create agent with SQL tools, using `instructions` as system prompt
    tools = [get_schema_tool, execute_sql_tool]
    agent = CodeAgent(
        tools=tools,
        model=model,
        instructions=instructions,
        max_steps=10,
        additional_authorized_imports=["json", "datetime"],
        planning_interval=1,
        return_full_result=False,
    )

    # Task: focus on the specific question + explicit JSON-only requirement
    task = (
        f"User ID: {user_id}\n"
        f"Database ID: {db_id}\n"
        f"Question: {question}\n\n"
        "Analyze this question using the database tools and return ONLY the JSON object "
        "in the specified format."
    )

    result = None
    try:
        result = agent.run(task)

        print(f"\n=== Analysis Agent Result ===")
        print(result)
        print(f"=========================\n")

        # Check if tool logs were created
        logs = get_tool_logs(run_id)
        if logs:
            tool_count = len(logs.get("tools", []))
            print(f"[Tool logs saved: logs/runs/{run_id}.json ({tool_count} tool calls)]")

        # CodeAgent usually returns a string; but keep dict handling as a safeguard
        if isinstance(result, dict):
            data = result
        else:
            result_str = str(result).strip()

            if "```json" in result_str:
                result_str = result_str.split("```json", 1)[1].split("```", 1)[0].strip()
            elif "```" in result_str:
                result_str = result_str.split("```", 1)[1].split("```", 1)[0].strip()

            # Try to find JSON object in the string
            start_idx = result_str.find("{")
            end_idx = result_str.rfind("}") + 1
            if start_idx != -1 and end_idx > start_idx:
                result_str = result_str[start_idx:end_idx]

            data = json.loads(result_str)

        # If data field is a JSON string, parse it
        if "data" in data and isinstance(data["data"], str):
            try:
                data["data"] = json.loads(data["data"])
            except Exception:
                # Keep as string if parsing fails
                pass

        # Parse into AnalysisResult
        analysis = AnalysisResult(**data)

        # Note: Validation is now done by the orchestrator with retry logic
        return analysis

    except Exception as e:
        print(f"Error in analysis agent: {e}")
        if result is not None:
            print(f"Raw result: {result}")

        # Return basic result
        return AnalysisResult(
            question=question,
            summary=f"Analysis encountered an error: {str(e)}. Raw output: {str(result)[:200] if result is not None else 'N/A'}",
            sql_queries=[],
            chart_type=None,
            x_column=None,
            y_column=None,
            data=None,
        )
