"""Shared helpers for structured LLM calls using OpenRouter API.

Provides utilities for calling LLMs with strict JSON schema enforcement,
similar to the pattern used in correct_sql_with_llm.
"""
import os
import json
import requests
from typing import Type, TypeVar
from pydantic import BaseModel

T = TypeVar('T', bound=BaseModel)


def get_json_schema(model_class: Type[BaseModel]) -> dict:
    """Get JSON schema from Pydantic model.

    Compatible with both Pydantic v1 and v2.

    Args:
        model_class: Pydantic model class

    Returns:
        JSON schema dictionary
    """
    try:
        # Pydantic v2
        schema = model_class.model_json_schema()
    except AttributeError:
        # Pydantic v1 fallback
        schema = model_class.schema()

    return schema


def call_structured_llm(
    system_prompt: str,
    user_prompt: str,
    model_class: Type[T],
    model: str = "openai/gpt-4.1",
    temperature: float = 0.0,
    max_tokens: int = 500
) -> T:
    """Call OpenRouter API with strict structured JSON output enforcement.

    Uses response_format to enforce schema at LLM level, ensuring type-safe
    responses that match the Pydantic model.

    Args:
        system_prompt: System prompt for the LLM
        user_prompt: User prompt/question
        model_class: Pydantic model class for response schema
        model: Model name (default: openai/gpt-4.1 which supports structured outputs)
        temperature: Sampling temperature (default: 0.0 for deterministic)
        max_tokens: Maximum tokens in response

    Returns:
        Instance of model_class with validated data

    Raises:
        requests.HTTPError: If API call fails
        ValidationError: If response doesn't match schema (shouldn't happen with strict mode)
    """
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY environment variable not set")

    # Get JSON schema from Pydantic model
    schema = get_json_schema(model_class)

    # Build API payload with structured output enforcement
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": model_class.__name__,
                "strict": True,  # Enforce strict schema adherence
                "schema": schema,
            },
        },
        "structured_outputs": True,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    # Call OpenRouter API
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=30,
    )
    response.raise_for_status()

    # Extract content from response
    result = response.json()
    message = result["choices"][0]["message"]
    content = message.get("content")

    # Parse with Pydantic (handles both dict and string)
    if isinstance(content, dict):
        return model_class.parse_obj(content)
    else:
        return model_class.parse_raw(content)
