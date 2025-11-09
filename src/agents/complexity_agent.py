"""Complexity classification agent.

Determines if a question is simple (1-2 SQL queries) or complex (needs decomposition).
Uses structured JSON LLM calls for type-safe, robust responses.
"""
from src.core.models import ComplexityResult
from src.agents.llm_helpers import call_structured_llm
from src.agents.agent_prompts import get_complexity_agent_prompt


def classify_complexity(question: str, schema_summary: str) -> ComplexityResult:
    """Classify if question is simple or complex.

    Simple: Can be answered with 1-2 SQL queries
    Complex: Needs multi-step decomposition

    Args:
        question: User's question
        schema_summary: Database schema description

    Returns:
        ComplexityResult with is_complex flag and reasoning
    """
    system_prompt = get_complexity_agent_prompt(schema_summary)
    user_prompt = f"""Question: {question}

Classify the question's complexity using the rules above."""

    try:
        return call_structured_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_class=ComplexityResult,
            model="openai/gpt-4.1",
            temperature=0.0,
            max_tokens=300
        )
    except Exception as e:
        print(f"Warning: Complexity classifier error: {e}")
        # Default to simple (conservative fallback)
        return ComplexityResult(
            is_complex=False,
            reason="Defaulting to simple analysis (classifier had API error)",
        )
