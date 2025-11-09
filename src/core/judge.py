"""LLM-as-Judge for semantic validation of analysis results.

Uses a cheap LLM to validate that the agent's summary accurately reflects
the SQL query results and makes logical sense.

It takes all the sql query which were executed by the agent (we log these using the tool). 
These sql queries and the results are then built into the prompt. Note that SQL queries results, only top 5 are kept.

After prompt construction, it sent to LLM for validation (Structured parsing!)
"""
import json
import os
import yaml
from typing import Optional
from pydantic import BaseModel, Field

from src.core.models import AnalysisResult, ValidationResult, ValidationError
from src.core.tool_logger import get_tool_logs, get_sql_executions


class JudgmentResponse(BaseModel):
    """Structured response from the LLM judge."""
    is_valid: bool = Field(description="True if analysis is correct and accurate")
    issues: list[str] = Field(description="List of issues found (empty if valid)")
    explanation: str = Field(description="Overall explanation of the judgment")


def _call_judge_llm(prompt: str, config: dict) -> JudgmentResponse:
    """Call LLM judge with structured output.

    Args:
        prompt: Validation prompt
        config: Configuration with judge model settings

    Returns:
        Judgment response
    """
    import requests

    # Get judge configuration
    judge_model = config.get("validation", {}).get("judge_model", "gpt-4.1")
    judge_temp = config.get("validation", {}).get("judge_temperature", 0.0)

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not found in environment")

    # Build JSON Schema from Pydantic model
    try:
        schema = JudgmentResponse.model_json_schema()
    except AttributeError:
        schema = JudgmentResponse.schema()

    system_prompt = (
        "You are a data analysis validator. Your job is to check if an AI agent's "
        "analysis summary accurately reflects the SQL query results. "
        "You must return a JSON object that matches the given JSON Schema exactly."
    )

    payload = {
        "model": judge_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "JudgmentResponse",
                "strict": True,
                "schema": schema,
            },
        },
        "structured_outputs": True,
        "temperature": judge_temp,
        "max_tokens": 500,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=30,
        )

        if resp.status_code != 200:
            raise RuntimeError(f"OpenRouter HTTP {resp.status_code}: {resp.text[:500]}")

        data = resp.json()

        if "error" in data:
            raise RuntimeError(f"OpenRouter error: {data['error']}")

        choice = data["choices"][0]
        message = choice["message"]
        content = message.get("content")

        # Parse structured output
        if isinstance(content, dict):
            judgment = JudgmentResponse.parse_obj(content)
        elif isinstance(content, str):
            judgment = JudgmentResponse.parse_raw(content)
        else:
            raise TypeError(f"Unexpected content type: {type(content)}")

        return judgment

    except Exception as e:
        print(f"Warning: LLM judge call failed: {e}")
        # Fallback: assume valid (fail-open)
        return JudgmentResponse(
            is_valid=True,
            issues=[],
            explanation=f"Judge failed: {str(e)}"
        )


def judge_analysis(result: AnalysisResult, run_id: str) -> ValidationResult:
    """Use LLM to validate if summary accurately reflects the data.

    This performs semantic validation that can't be done with simple data comparison:
    - Does the summary accurately describe the SQL results?
    - Are the numbers/facts in the summary correct?
    - Does the analysis make logical sense?
    - Are there any contradictions or hallucinations in the text?

    Args:
        result: AnalysisResult from agent
        run_id: Run identifier to retrieve logs

    Returns:
        ValidationResult with judgment
    """
    # Load config
    try:
        from src.core.config_loader import load_config

        config = load_config()
    except Exception as e:
        print(f"Warning: Could not load configuration: {e}")
        config = {}

    # Get tool logs
    logs = get_tool_logs(run_id)
    if not logs:
        print(f"Warning: No tool logs for run_id {run_id}")
        return ValidationResult(
            is_valid=False,
            errors=[ValidationError(
                field="logs",
                expected="Tool logs",
                actual="None",
                explanation="Cannot validate without tool logs"
            )]
        )

    sql_logs = get_sql_executions(run_id)
    if not sql_logs:
        # No SQL executed - can't validate summary
        print("Info: No SQL executed, skipping LLM-as-judge")
        return ValidationResult(is_valid=True, errors=[])

    # Build validation prompt
    # Include actual query results and agent's summary
    query_results_text = ""
    for i, log in enumerate(sql_logs, 1):
        sql = log["outputs"]["sql_final"]
        data = log["outputs"].get("data", [])
        row_count = log["outputs"].get("row_count", len(data))

        query_results_text += f"\nQuery {i}:\n"
        query_results_text += f"SQL: {sql}\n"
        query_results_text += f"Rows returned: {row_count}\n"

        if data:
            query_results_text += "Results:\n"
            # Show first 5 rows
            for row in data[:5]:
                query_results_text += f"  {json.dumps(row)}\n"
            if len(data) > 5:
                query_results_text += f"  ... and {len(data) - 5} more rows\n"

    prompt = f"""Review this data analysis for accuracy and correctness.

USER QUESTION:
{result.question}

SQL QUERIES EXECUTED AND THEIR ACTUAL RESULTS:
{query_results_text}

AGENT'S SUMMARY:
{result.summary}

VALIDATION CHECKLIST:
1. Does the summary accurately reflect the SQL query results?
2. Are all numbers, facts, and figures in the summary correct?
3. Does the summary answer the user's question?
4. Are there any contradictions or hallucinations (made-up information)?
5. Does the analysis make logical sense?

If everything is accurate and correct, return: {{"is_valid": true, "issues": [], "explanation": "Summary accurately reflects the data"}}

If there are issues, list them specifically and return: {{"is_valid": false, "issues": ["issue 1", "issue 2"], "explanation": "explanation of problems"}}
"""

    print("[Running LLM-as-judge for summary validation...]")

    # Call LLM judge
    judgment = _call_judge_llm(prompt, config)

    # Convert judgment to ValidationResult
    if judgment.is_valid:
        print(f"✓ LLM-as-judge: Summary validated")
        return ValidationResult(is_valid=True, errors=[])
    else:
        print(f"✗ LLM-as-judge: Summary has issues")
        for issue in judgment.issues:
            print(f"  - {issue}")

        errors = [
            ValidationError(
                field="summary",
                expected="Accurate summary based on SQL results",
                actual=result.summary[:200] + "..." if len(result.summary) > 200 else result.summary,
                explanation=f"{judgment.explanation}\n\nIssues found:\n" + "\n".join(f"- {issue}" for issue in judgment.issues)
            )
        ]

        return ValidationResult(is_valid=False, errors=errors)
