"""Orchestrator: deterministic flow controller for the agent system.

This is the brain of the system - plain Python logic that coordinates agents.
No complex abstractions, easy to debug and understand.
"""
import yaml
from typing import Optional, Tuple

from src.core.models import AnalysisResult, VisualizationResult, ValidationError
from src.core.database import DatabaseRegistry, get_schema
from src.agents.clarity_agent import run_clarity
from src.agents.complexity_agent import classify_complexity
from src.agents.analysis_agent import run_simple_analysis
from src.agents.visualization_agent import run_viz
from src.core.validator import validate_result
from src.core.judge import judge_analysis
from src.core.tool_logger import get_run_id


def run_request(
    user_id: str,
    db_id: str,
    question: str,
    steps: Optional[list[str]] = None
) -> Tuple[Optional[AnalysisResult], Optional[VisualizationResult], Optional[str]]:
    """Run a complete analysis request through the agent pipeline.

    This is the main entry point that coordinates all agents in a deterministic flow:
    1. Permission check
    2. Schema retrieval (ALWAYS executed - required by all agents)
    3. Clarity check
    4. Complexity classification
    5. Analysis (simple for v1, complex in future)
    6. Visualization

    Args:
        user_id: User making the request
        db_id: Database to query
        question: Natural language question
        steps: Optional list of steps to execute. Valid values:
            - "permission_check"
            - "clarity_check"
            - "complexity_classification"
            - "analysis"
            - "visualization"
            If None or empty, all steps are executed (default behavior).

            Note: Schema retrieval always runs automatically as it's required
            by clarity, complexity, and analysis agents.

    Returns:
        Tuple of (AnalysisResult, VisualizationResult, clarification_message)
        - If clarification needed: (None, None, message)
        - If successful: (analysis, viz_or_none, None)
        - If error: Returns analysis with error message
    """
    # Normalize steps list
    # Note: schema_retrieval is not in this list - it always runs
    if steps is None or len(steps) == 0:
        # Default: run all steps
        enabled_steps = {
            "permission_check",
            "clarity_check",
            "complexity_classification",
            "analysis",
            "visualization"
        }
    else:
        enabled_steps = set(steps)

    print(f"\n{'='*60}")
    print(f"Processing Request")
    print(f"{'='*60}")
    print(f"User: {user_id}")
    print(f"Database: {db_id}")
    print(f"Question: {question}")
    if steps:
        print(f"Steps: {', '.join(steps)}")
    print(f"{'='*60}\n")

    # Step 1: Permission Check
    registry = DatabaseRegistry()

    if "permission_check" in enabled_steps:
        print("Step 1: Checking permissions...")
        try:
            registry.assert_can_access(user_id, db_id)
            print(f"✓ User '{user_id}' has access to '{db_id}'")
        except (PermissionError, ValueError) as e:
            print(f"✗ Permission denied: {e}")
            return (None, None, f"Permission denied: {str(e)}")
    else:
        print("Step 1: Permission check [SKIPPED]")

    # Step 2: Get Schema (ALWAYS executed - required by all agents)
    print("\nStep 2: Retrieving database schema...")
    try:
        schema_summary = get_schema(db_id, registry)
        print(f"✓ Schema retrieved ({len(schema_summary)} characters)")
        # Print first few lines for debugging
        schema_lines = schema_summary.split('\n')[:10]
        print("Schema preview:")
        for line in schema_lines:
            print(f"  {line}")
    except Exception as e:
        print(f"✗ Schema retrieval failed: {e}")
        return (None, None, f"Failed to retrieve schema: {str(e)}")

    # Step 3: Clarity Check
    if "clarity_check" in enabled_steps:
        print("\nStep 3: Checking if we have enough info to answer...")
        try:
            clarity = run_clarity(question, schema_summary)
            print(f"Clarity result: enough_info={clarity.enough_info}")
            print(f"Message: {clarity.message}")

            if not clarity.enough_info:
                print("✗ Insufficient information to answer")
                return (None, None, clarity.message)

            print("✓ We have enough information to proceed")
        except Exception as e:
            print(f"⚠ Clarity check error (continuing anyway): {e}")
            # Continue even if clarity check fails
    else:
        print("\nStep 3: Clarity check [SKIPPED]")

    # Step 4: Complexity Classification
    if "complexity_classification" in enabled_steps:
        print("\nStep 4: Classifying question complexity...")
        try:
            complexity = classify_complexity(question, schema_summary)
            print(f"Complexity: is_complex={complexity.is_complex}")
            print(f"Reason: {complexity.reason}")

            # For v1, we log complexity but always use simple analysis
            if complexity.is_complex:
                print("⚠ Complex question detected - using simple analysis for v1")
                print("  (Future: implement multi-step planning)")
        except Exception as e:
            print(f"⚠ Complexity classification error (defaulting to simple): {e}")
    else:
        print("\nStep 4: Complexity classification [SKIPPED]")

    # Step 5: Analysis with validation retry loop
    analysis = None

    if "analysis" in enabled_steps:
        print("\nStep 5: Running analysis with validation...")

        # Load config for max retries
        try:
            from src.core.config_loader import load_config

            config = load_config()
        except Exception as e:
            print(f"Warning: Could not load configuration: {e}")
            config = {}

        max_retries = config.get("validation", {}).get("max_retries", 3)
        previous_errors: Optional[list[ValidationError]] = None

        for attempt in range(1, max_retries + 1):
            print(f"\n[Attempt {attempt}/{max_retries}]")

            try:
                # Run analysis (pass previous errors for retry feedback)
                analysis = run_simple_analysis(
                    user_id, db_id, question, schema_summary,
                    previous_errors=previous_errors
                )

                print(f"✓ Analysis complete")
                print(f"Summary: {analysis.summary[:100]}...")
                print(f"SQL queries executed: {len(analysis.sql_queries)}")

                # Get run_id for validation
                run_id = get_run_id()
                if not run_id:
                    print("Warning: No run_id found, skipping validation")
                    break

                # Validate data against tool logs
                print(f"\n[Validating data against tool logs...]")
                data_validation = validate_result(analysis, run_id)

                if not data_validation.is_valid:
                    print(f"✗ Data validation failed: {len(data_validation.errors)} error(s)")
                    for err in data_validation.errors:
                        print(f"  - {err.field}: {err.explanation[:80]}...")

                    if attempt < max_retries:
                        previous_errors = data_validation.errors
                        print(f"→ Retrying with error feedback...")
                        continue
                    else:
                        # Final attempt failed
                        print(f"✗ All {max_retries} attempts failed validation")
                        analysis.validation_status = "failed_validation"
                        analysis.validation_errors = data_validation.errors
                        break

                # Data is valid - now run LLM-as-judge for summary validation
                print(f"\n[Running LLM-as-judge for summary validation...]")
                summary_validation = judge_analysis(analysis, run_id)

                if not summary_validation.is_valid:
                    print(f"✗ Summary validation failed")
                    for err in summary_validation.errors:
                        print(f"  - {err.explanation[:80]}...")

                    if attempt < max_retries:
                        previous_errors = summary_validation.errors
                        print(f"→ Retrying with error feedback...")
                        continue
                    else:
                        # Final attempt failed
                        print(f"✗ All {max_retries} attempts failed validation")
                        analysis.validation_status = "failed_validation"
                        analysis.validation_errors = summary_validation.errors
                        break

                # All validations passed!
                print(f"✓ All validations passed")
                analysis.validation_status = "valid"
                analysis.validation_errors = None
                break

            except Exception as e:
                print(f"✗ Analysis failed with exception: {e}")
                if attempt < max_retries:
                    print(f"→ Retrying...")
                    continue
                else:
                    # Return a basic error result
                    analysis = AnalysisResult(
                        question=question,
                        summary=f"Analysis failed with error: {str(e)}",
                        sql_queries=[],
                        chart_type=None,
                        x_column=None,
                        y_column=None,
                        data=None,
                        validation_status="error",
                        validation_errors=None
                    )
                    return (analysis, None, None)
    else:
        print("\nStep 5: Analysis [SKIPPED]")

    # Print final result summary
    if analysis:
        print(f"\n{'='*60}")
        print(f"Analysis Result Summary:")
        print(f"  Status: {analysis.validation_status or 'unknown'}")
        if analysis.validation_status == "failed_validation" and analysis.validation_errors:
            print(f"  ⚠ Validation issues: {len(analysis.validation_errors)}")
        print(f"  Chart suggested: {analysis.chart_type}")
        print(f"{'='*60}")

    # Step 6: Visualization
    viz = None
    if "visualization" in enabled_steps:
        print("\nStep 6: Creating visualizations...")
        if analysis and analysis.chart_type and analysis.data:
            try:
                viz = run_viz(analysis)
                if viz:
                    print(f"✓ Visualization complete")
                    print(f"Charts created: {len(viz.image_paths)}")
                    for path in viz.image_paths:
                        print(f"  - {path}")
                else:
                    print("⚠ No visualization created")
            except Exception as e:
                print(f"⚠ Visualization failed (continuing without charts): {e}")
        else:
            print("⊘ No visualization needed (no analysis or no chart specified)")
    else:
        print("\nStep 6: Visualization [SKIPPED]")

    print(f"\n{'='*60}")
    print("Request Complete")
    print(f"{'='*60}\n")

    return (analysis, viz, None)


def run_request_simple(user_id: str, db_id: str, question: str) -> dict:
    """Simplified version of run_request that returns a dictionary.

    Useful for testing and simple integrations.

    Args:
        user_id: User making the request
        db_id: Database to query
        question: Natural language question

    Returns:
        Dictionary with keys: success, analysis, visualization, error
    """
    analysis, viz, clarification = run_request(user_id, db_id, question)

    if clarification:
        return {
            'success': False,
            'analysis': None,
            'visualization': None,
            'error': clarification
        }

    return {
        'success': True,
        'analysis': analysis.dict() if analysis else None,
        'visualization': viz.dict() if viz else None,
        'error': None
    }


# Future: Complex analysis with multi-step planning
def run_complex_analysis(user_id: str, db_id: str, question: str, schema_summary: str):
    """Run complex multi-step analysis (future implementation).

    This would:
    1. Use a planner agent to decompose the question into steps
    2. Execute each step sequentially or in parallel
    3. Combine results into final analysis

    Args:
        user_id: User ID
        db_id: Database ID
        question: Complex question
        schema_summary: Database schema

    Returns:
        AnalysisResult
    """
    # TODO: Implement when needed
    raise NotImplementedError(
        "Complex analysis not yet implemented. "
        "For v1, all questions use simple analysis."
    )
