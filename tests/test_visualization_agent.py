"""Tests for visualization agent.

Tests that the visualization agent can create charts from AnalysisResult data
and returns valid VisualizationResult with existing image paths.
"""
import pytest
from pathlib import Path
from src.core.models import AnalysisResult, VisualizationResult
from src.agents.visualization_agent import run_viz


def test_visualization_agent_bar_chart():
    """Test that visualization agent creates a bar chart and returns valid paths."""
    # Create sample AnalysisResult
    analysis = AnalysisResult(
        question="What are the top 5 products by revenue?",
        summary="Top 5 products with highest revenue are shown in the chart.",
        sql_queries=["SELECT product, revenue FROM sales ORDER BY revenue DESC LIMIT 5"],
        chart_type="bar",
        x_column="product",
        y_column="revenue",
        data=[
            {"product": "Product A", "revenue": 5000},
            {"product": "Product B", "revenue": 4500},
            {"product": "Product C", "revenue": 4000},
            {"product": "Product D", "revenue": 3500},
            {"product": "Product E", "revenue": 3000}
        ]
    )

    # Run visualization agent
    result = run_viz(analysis)

    # Assertions
    assert result is not None, "Visualization agent should return a result"
    assert isinstance(result, VisualizationResult), "Result should be VisualizationResult"
    assert len(result.image_paths) > 0, "Should have at least one image path"
    assert result.caption, "Should have a caption"

    # Check that all image paths exist
    for image_path in result.image_paths:
        path = Path(image_path)
        assert path.exists(), f"Image file should exist at {image_path}"
        assert path.suffix == '.png', f"Image should be a PNG file"
        assert path.parent.name == 'plots', f"Image should be in plots/ directory"


def test_visualization_agent_line_chart():
    """Test that visualization agent creates a line chart and returns valid paths."""
    # Create sample AnalysisResult with time-series data
    analysis = AnalysisResult(
        question="Show monthly revenue trend for 2024",
        summary="Revenue has been increasing steadily from January to June 2024.",
        sql_queries=["SELECT month, revenue FROM monthly_sales WHERE year = 2024"],
        chart_type="line",
        x_column="month",
        y_column="revenue",
        data=[
            {"month": "January", "revenue": 10000},
            {"month": "February", "revenue": 12000},
            {"month": "March", "revenue": 15000},
            {"month": "April", "revenue": 18000},
            {"month": "May", "revenue": 20000},
            {"month": "June", "revenue": 22000}
        ]
    )

    # Run visualization agent
    result = run_viz(analysis)

    # Assertions
    assert result is not None, "Visualization agent should return a result"
    assert isinstance(result, VisualizationResult), "Result should be VisualizationResult"
    assert len(result.image_paths) > 0, "Should have at least one image path"
    assert result.caption, "Should have a caption"

    # Check that all image paths exist
    for image_path in result.image_paths:
        path = Path(image_path)
        assert path.exists(), f"Image file should exist at {image_path}"
        assert path.suffix == '.png', f"Image should be a PNG file"
        assert path.parent.name == 'plots', f"Image should be in plots/ directory"


def test_visualization_agent_no_chart_needed():
    """Test that visualization agent returns None when no chart is needed."""
    # Create AnalysisResult without chart_type
    analysis = AnalysisResult(
        question="How many customers are there?",
        summary="There are 150 customers in total.",
        sql_queries=["SELECT COUNT(*) FROM customers"],
        chart_type=None,  # No visualization needed
        x_column=None,
        y_column=None,
        data=None
    )

    # Run visualization agent
    result = run_viz(analysis)

    # Should return None when no chart is needed
    assert result is None, "Should return None when chart_type is None"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])