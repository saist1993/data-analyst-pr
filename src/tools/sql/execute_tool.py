"""SQL execution tool with automatic error correction.

Provides safe SQL query execution with intelligent error recovery using OpenRouter
structured outputs + Pydantic.
"""
import json
import os
import yaml
from typing import Tuple

import requests
from pydantic import BaseModel, Field
from smolagents import tool

from src.agents.base import get_registry
from src.core.database import execute_sql
from src.core.tool_logger import log_tool_execution, get_run_id


class CorrectedSQL(BaseModel):
    """Structured output for SQL correction."""
    sql: str = Field(description="The corrected SQL query")
    fix_description: str = Field(description="Brief explanation of what was fixed")


def _get_corrected_sql_json_schema() -> dict:
    """Build JSON Schema for CorrectedSQL, compatible with OpenRouter."""
    # Pydantic v2: model_json_schema; v1: schema
    try:
        schema = CorrectedSQL.model_json_schema()
    except AttributeError:  # Pydantic v1 fallback
        schema = CorrectedSQL.schema()
    return schema


def correct_sql_with_llm(
    original_sql: str,
    error: str,
    config: dict
) -> Tuple[str, str]:
    """Use OpenRouter with structured outputs to correct a malformed SQL query.

    Uses OpenRouter's `response_format: {type: json_schema}` to enforce the
    CorrectedSQL schema, then validates with Pydantic for type-safety.

    Args:
        original_sql: The SQL query that failed
        error: Error message from database
        config: Configuration dict with correction settings

    Returns:
        Tuple of (corrected_sql, fix_description)
    """
    # Get model + temperature from config
    # IMPORTANT: This should be an OpenRouter model id, e.g. "openai/gpt-4o-mini"
    model = config.get(
        "sql_execution", {}
    ).get("correction_model", "openai/gpt-4o-mini")
    temp = config.get("sql_execution", {}).get("correction_temperature", 0.1)

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not found in environment")

    # Build JSON Schema from Pydantic model
    corrected_sql_schema = _get_corrected_sql_json_schema()

    # System + user separation (helps with structured outputs)
    system_prompt = (
        "You are a SQL correction assistant. "
        "You receive a failing SQLite query and an error message. "
        "You must return a JSON object that matches the given JSON Schema exactly."
    )

    user_prompt = f"""Fix this SQLite query.

FAILED QUERY:
{original_sql}

ERROR MESSAGE:
{error}

INSTRUCTIONS:
- Fix the SQL syntax error.
- Follow SQLite syntax rules strictly.
- Do not change the query's intent or logic.
- Common fixes: typos (FORM->FROM, SELCT->SELECT, WERE->WHERE), wrong column/table names, syntax errors.
- Keep the query as close to the original as possible.
"""

    # OpenRouter chat/completions payload with structured outputs
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        # Structured outputs via JSON Schema
        # Docs: https://openrouter.ai/docs/features/structured-outputs
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "CorrectedSQL",
                "strict": True,
                "schema": corrected_sql_schema,
            },
        },
        # Hint to OpenRouter to route to models supporting structured outputs
        "structured_outputs": True,
        "temperature": temp,
        "max_tokens": 300,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        # Optional attribution headers
        # "HTTP-Referer": "<YOUR_SITE_URL>",
        # "X-Title": "data-analyst-sql-correction",
    }

    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=30,
        )
        if resp.status_code != 200:
            raise RuntimeError(
                f"OpenRouter HTTP {resp.status_code}: {resp.text[:500]}"
            )

        data = resp.json()

        if "error" in data:
            # OpenRouter-style error payload
            raise RuntimeError(
                f"OpenRouter error: {data['error']}"
            )

        # Expect OpenAI-style chat completion response
        choice = data["choices"][0]
        message = choice["message"]
        content = message.get("content")

        # For structured outputs, OpenRouter docs show content is the JSON object
        # that matches the schema. We handle both dict and string just in case.
        if isinstance(content, dict):
            obj = CorrectedSQL.parse_obj(content)
        elif isinstance(content, str):
            obj = CorrectedSQL.parse_raw(content)
        else:
            raise TypeError(
                f"Unexpected OpenRouter message.content type: {type(content)}"
            )

        return obj.sql, obj.fix_description

    except Exception as e:
        print(f"Warning: SQL correction LLM call failed: {e}")
        # Fallback: return original with error note
        return original_sql, f"Correction failed: {str(e)}"


@tool
def execute_sql_tool(db_id: str, sql: str) -> str:
    """Execute a SQL query with automatic error correction.

    FEATURES:
    - Executes SELECT queries only (read-only, max 100 rows; enforced at DB layer)
    - Automatically corrects SQL syntax errors using OpenRouter structured outputs
    - Uses Pydantic JSON Schema for reliable structured parsing
    - Retries up to 3 times with intelligent fixes (configurable)
    - Returns final SQL used and correction details

    ERROR CORRECTION:
    Automatically fixes common SQL errors:
    - Typos: FORM -> FROM, SELCT -> SELECT, WERE -> WHERE
    - Wrong column/table names (best-effort based on error messages)
    - Syntax errors, missing keywords, incorrect operators

    RETURN FORMAT:
    Success (no correction needed):
    {
        "data": [...],
        "sql_final": "SELECT * FROM customers"
    }

    Success (after correction):
    {
        "data": [...],
        "sql_final": "SELECT * FROM customers",
        "sql_original": "SELECT * FORM customers",
        "corrected": true,
        "fix_description": "Fixed typo: FORM -> FROM",
        "correction_attempts": 1
    }

    Failure (all retries exhausted):
    "ERROR: {original_error_message}"

    IMPORTANT: Only SELECT queries are allowed.

    Args:
        db_id: Database identifier (e.g., "sales_demo")
        sql: SQL SELECT query to execute

    Returns:
        JSON string with query results and execution metadata
    """
    registry = get_registry()
    original_sql = sql
    original_error = None

    # Load config for retry settings
    try:
        from src.core.config_loader import load_config

        config = load_config()
    except Exception as e:
        print(f"Warning: Could not load configuration: {e}")
        config = {}

    max_retries = config.get("sql_execution", {}).get("max_retries", 3)

    # Attempt 1: Try original query
    try:
        results = execute_sql(db_id, sql, limit=100, registry=registry)
        # Success - return simple format
        result_data = {
            "data": results,
            "sql_final": sql,
        }

        # Log tool execution
        log_tool_execution(
            tool_name="execute_sql_tool",
            inputs={"db_id": db_id, "sql": sql},
            outputs={
                "sql_final": sql,
                "row_count": len(results) if results else 0,
                "data": results,
                "corrected": False
            }
        )

        return json.dumps(result_data, indent=2, default=str)
    except Exception as e:
        original_error = str(e)
        last_error = original_error
        print(f"SQL execution failed: {last_error}")
        print(f"Attempting automatic correction (max {max_retries} retries)...")

    # Retry with LLM corrections
    for attempt in range(max_retries):
        try:
            print(f"Correction attempt {attempt + 1}/{max_retries}...")

            corrected_sql, fix_desc = correct_sql_with_llm(
                original_sql=original_sql,
                error=last_error,
                config=config,
            )

            print(f"Trying corrected SQL: {corrected_sql[:100]}...")

            # Try corrected query
            results = execute_sql(db_id, corrected_sql, limit=100, registry=registry)

            # Success! Return with correction details
            print(f"✓ Correction successful on attempt {attempt + 1}")

            result_data = {
                "data": results,
                "sql_final": corrected_sql,
                "sql_original": original_sql,
                "corrected": True,
                "fix_description": fix_desc,
                "correction_attempts": attempt + 1,
            }

            # Log tool execution
            log_tool_execution(
                tool_name="execute_sql_tool",
                inputs={"db_id": db_id, "sql": original_sql},
                outputs={
                    "sql_final": corrected_sql,
                    "sql_original": original_sql,
                    "row_count": len(results) if results else 0,
                    "data": results,
                    "corrected": True,
                    "fix_description": fix_desc,
                    "correction_attempts": attempt + 1
                }
            )

            return json.dumps(result_data, indent=2, default=str)

        except Exception as e:
            last_error = str(e)
            print(f"  Attempt {attempt + 1} failed: {last_error}")
            # Continue to next retry

    # All retries exhausted - return original error
    print(f"✗ All {max_retries} correction attempts failed")

    # Log failed execution
    log_tool_execution(
        tool_name="execute_sql_tool",
        inputs={"db_id": db_id, "sql": original_sql},
        outputs={
            "error": original_error,
            "correction_attempts": max_retries,
            "corrected": False
        }
    )

    return f"ERROR: {original_error}"
