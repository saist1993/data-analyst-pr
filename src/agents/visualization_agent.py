"""Data visualization agent.

Creates charts and visualizations from analysis results using plotting tools.
"""
import json
from typing import Optional
from smolagents import CodeAgent

from src.core.models import AnalysisResult, VisualizationResult
from src.core import plotting
from src.agents.base import make_llm
from src.tools.visualization import get_visualization_tools
from src.agents.agent_prompts import get_visualization_agent_prompt


def run_viz(analysis: AnalysisResult) -> Optional[VisualizationResult]:
    """Create visualizations from analysis results.

    Args:
        analysis: AnalysisResult from analysis agent

    Returns:
        VisualizationResult with image paths, or None if no viz needed
    """
    if not analysis.chart_type or not analysis.data:
        print("No visualization needed (no chart_type or data)")
        return None

    # Get prompt from external file
    system_prompt = get_visualization_agent_prompt(
        summary=analysis.summary,
        chart_type=analysis.chart_type,
        x_column=analysis.x_column or "unknown",
        y_column=analysis.y_column or "unknown"
    )

    model = make_llm(temperature=0.0)

    tools = get_visualization_tools()
    agent = CodeAgent(
        tools=tools,
        model=model,
        max_steps=5,
        instructions=system_prompt,
        additional_authorized_imports=['json']
    )

    # Prepare data as JSON string
    # data_json = json.dumps(analysis.data)

    # Combine system prompt with user prompt
    full_prompt = f"""
    You already have access to a Python variable `data` that contains the rows to plot.
Do NOT recreate `data` manually – always reuse the `data` variable that is passed in.

Create visualization(s) for this analysis.


Chart type: {analysis.chart_type}
X column: {analysis.x_column}
Y column: {analysis.y_column}

Use the plotting tools to create appropriate chart(s). Return JSON with image_paths and caption.
"""

    try:
        result = agent.run(full_prompt, additional_args={"data": analysis.data})

        print(f"\n=== Visualization Agent Result ===")
        print(result)
        print(f"==============================\n")

        # CodeAgent returns a dict directly, not a JSON string
        if isinstance(result, dict):
            data = result
        else:
            # Fallback: try to parse as JSON string
            result_str = str(result).strip()

            if '```json' in result_str:
                result_str = result_str.split('```json')[1].split('```')[0].strip()
            elif '```' in result_str:
                result_str = result_str.split('```')[1].split('```')[0].strip()

            # Find JSON object
            start_idx = result_str.find('{')
            end_idx = result_str.rfind('}') + 1
            if start_idx != -1 and end_idx > start_idx:
                result_str = result_str[start_idx:end_idx]

            data = json.loads(result_str)

        return VisualizationResult(**data)

    except Exception as e:
        print(f"Warning: Visualization agent error: {e}")
        print(f"Raw result: {result}")

        # Try to create viz directly
        try:
            if analysis.chart_type == 'bar':
                path = plotting.plot_bar(
                    analysis.data,
                    analysis.x_column,
                    analysis.y_column,
                    title=f"Analysis: {analysis.question[:50]}"
                )
                return VisualizationResult(
                    image_paths=[path],
                    caption=f"Bar chart showing {analysis.y_column} by {analysis.x_column}"
                )
            elif analysis.chart_type == 'line':
                path = plotting.plot_line(
                    analysis.data,
                    analysis.x_column,
                    analysis.y_column,
                    title=f"Analysis: {analysis.question[:50]}"
                )
                return VisualizationResult(
                    image_paths=[path],
                    caption=f"Line chart showing {analysis.y_column} over {analysis.x_column}"
                )
        except Exception as e2:
            print(f"Fallback visualization also failed: {e2}")
            return None
