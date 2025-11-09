"""Visualization tools for creating charts.

Provides bar, line, and histogram plotting tools for the visualization agent.
"""
import json
from smolagents import tool

from src.core import plotting


@tool
def plot_bar_tool(data_json: str, x: str, y: str, title: str) -> str:
    """Create a bar chart from data.

    Args:
        data_json: JSON string with list of dictionaries containing data
        x: Column name for x-axis (categorical)
        y: Column name for y-axis (numeric values)
        title: Chart title

    Returns:
        File path to saved chart
    """
    data = json.loads(data_json)
    return plotting.plot_bar(data, x, y, title)


@tool
def plot_line_tool(data_json: str, x: str, y: str, title: str) -> str:
    """Create a line chart from data.

    Args:
        data_json: JSON string with list of dictionaries containing data
        x: Column name for x-axis
        y: Column name for y-axis (numeric values)
        title: Chart title

    Returns:
        File path to saved chart
    """
    data = json.loads(data_json)
    return plotting.plot_line(data, x, y, title)


@tool
def plot_histogram_tool(data_json: str, column: str, title: str, bins: int = 20) -> str:
    """Create a histogram from data.

    Args:
        data_json: JSON string with list of dictionaries containing data
        column: Column name to create histogram for
        title: Chart title
        bins: Number of bins (default 20)

    Returns:
        File path to saved chart
    """
    data = json.loads(data_json)
    return plotting.plot_histogram(data, column, title, bins=bins)


def get_visualization_tools():
    """Get all visualization tools for use in agents.

    Returns:
        List of all visualization tool functions
    """
    return [plot_bar_tool, plot_line_tool, plot_histogram_tool]
