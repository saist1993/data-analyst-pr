"""Clarity checking agent.

Determines if the database schema contains enough information to answer a question.
It also checks if the question is in scope (would result in negative for greetings and things)

Uses structured JSON LLM calls for type-safe, robust responses.
"""
from src.core.models import ClarityResult
from src.agents.llm_helpers import call_structured_llm
from src.agents.agent_prompts import get_clarity_agent_prompt


def run_clarity(question: str, schema_summary: str) -> ClarityResult:
    """Check if database schema has enough information to answer the question.

    Args:
        question: User's question
        schema_summary: Database schema description

    Returns:
        ClarityResult with enough_info boolean and explanatory message
    """
    system_prompt = get_clarity_agent_prompt(schema_summary)
    user_prompt = f"""Question: {question}

Analyze if we can answer this with the available schema."""

    try:
        return call_structured_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_class=ClarityResult,
            model="openai/gpt-4.1",
            temperature=0.0,
            max_tokens=300
        )
    except Exception as e:
        print(f"Warning: Clarity agent error: {e}")
        # Fallback: proceed with analysis (permissive default)
        return ClarityResult(
            enough_info=True,
            message="Proceeding with analysis (clarity check had API error)",
        )
