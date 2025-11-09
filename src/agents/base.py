"""Base agent functionality: LLM initialization and registry management.

Shared utilities used by all agents.
"""
import os
import yaml
from typing import Optional
from smolagents import LiteLLMModel

from src.core.database import DatabaseRegistry


# Global registry instance (loaded once)
_registry: Optional[DatabaseRegistry] = None


def get_registry() -> DatabaseRegistry:
    """Get or create global registry instance."""
    global _registry
    if _registry is None:
        _registry = DatabaseRegistry()
    return _registry


def make_llm(temperature: float = 0.0) -> LiteLLMModel:
    """Create LiteLLM model from config.

    Args:
        temperature: Sampling temperature (0.0 for deterministic)

    Returns:
        LiteLLMModel instance configured for OpenRouter GPT-4
    """
    # Load config
    from src.core.config_loader import load_config
    config = load_config()

    llm_config = config.get('llm', {})

    # Get API key from env or config
    api_key = os.environ.get('OPENROUTER_API_KEY') or llm_config.get('api_key')
    if not api_key:
        raise ValueError(
            "OpenRouter API key not found. Set OPENROUTER_API_KEY environment variable "
            "or add 'api_key' to llm section in config/llm.yaml"
        )

    model_id = llm_config.get('model', 'openai/gpt-4')
    max_tokens = llm_config.get('max_tokens', 2000)

    print(f"✓ Initialized LLM: {model_id} (temp={temperature})")

    return LiteLLMModel(
        model_id=model_id,
        api_key=api_key,
        api_base="https://openrouter.ai/api/v1",
        temperature=temperature,
        max_tokens=max_tokens
    )
