"""Pydantic models for all data contracts.

This module is completely framework-agnostic - no smolagents or agent framework imports.
These models serve as stable APIs between modules and make the system easy to test.
"""
from typing import Optional
from pydantic import BaseModel, Field


class ClarityResult(BaseModel):
    """Result from the clarity checking agent.

    Determines if we have enough information to answer the user's question.
    """
    enough_info: bool = Field(description="Whether we have sufficient information to answer")
    message: str = Field(description="Explanation or clarification request")


class ComplexityResult(BaseModel):
    """Result from the complexity classification agent.

    Determines if a question is simple (1-2 SQLs) or complex (needs decomposition).
    """
    is_complex: bool = Field(description="True if question needs multi-step decomposition")
    reason: str = Field(description="Explanation of complexity assessment")


class ValidationError(BaseModel):
    """A single validation error detected in agent output.

    Used for reporting specific issues without auto-correcting them.
    """
    field: str = Field(description="Field that has the error (e.g., 'data', 'summary', 'sql_queries')")
    expected: str = Field(description="What the correct value should be")
    actual: str = Field(description="What the agent actually returned")
    explanation: str = Field(description="Detailed explanation of the mismatch")


class ValidationResult(BaseModel):
    """Result of validating an agent's output against tool logs.

    Contains validation status and list of errors (if any).
    """
    is_valid: bool = Field(description="True if all validations passed")
    errors: list[ValidationError] = Field(
        default_factory=list,
        description="List of validation errors (empty if valid)"
    )


class AnalysisResult(BaseModel):
    """Result from the data analysis agent.

    Contains the analysis summary, SQL queries executed, and data for visualization.
    """
    question: str = Field(description="Original user question")
    summary: str = Field(description="Natural language summary of findings")
    sql_queries: list[str] = Field(description="List of SQL queries executed")
    chart_type: Optional[str] = Field(
        default=None,
        description="Suggested chart type: 'bar', 'line', 'histogram', or None"
    )
    x_column: Optional[str] = Field(default=None, description="X-axis column name for plotting")
    y_column: Optional[str] = Field(default=None, description="Y-axis column name for plotting")
    data: Optional[list[dict]] = Field(
        default=None,
        description="Data for visualization as list of dicts (e.g., [{'name': 'A', 'value': 10}])"
    )
    validation_status: Optional[str] = Field(
        default=None,
        description="Validation status: 'valid', 'failed_validation', or None"
    )
    validation_errors: Optional[list[ValidationError]] = Field(
        default=None,
        description="List of validation errors if validation failed"
    )


class VisualizationResult(BaseModel):
    """Result from the visualization agent.

    Contains paths to generated chart images and captions.
    """
    image_paths: list[str] = Field(description="List of file paths to generated charts")
    caption: str = Field(description="Description of the visualizations created")


class PlanStep(BaseModel):
    """A single step in a complex query plan (future extension).

    For multi-step question decomposition.
    """
    step_number: int = Field(description="Order of this step")
    description: str = Field(description="What this step does")
    depends_on: list[int] = Field(default_factory=list, description="Which previous steps this depends on")
    sql_query: Optional[str] = Field(default=None, description="SQL query for this step")


class Plan(BaseModel):
    """Complete plan for answering a complex question (future extension)."""
    question: str = Field(description="Original complex question")
    steps: list[PlanStep] = Field(description="Ordered list of steps to execute")
    reasoning: str = Field(description="Why this decomposition was chosen")
