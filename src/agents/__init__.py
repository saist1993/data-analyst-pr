"""AI Agents for analysis and visualization.

Public API:
- run_clarity: Check if we have enough info to answer
- classify_complexity: Determine if question is simple or complex
- run_simple_analysis: Execute SQL-based analysis
- run_viz: Create visualizations from analysis results

Note:
- We import the concrete agent modules lazily inside each function 
to avoid circular imports at package import time.
"""
# from src.agents.clarity_agent import run_clarity
# from src.agents.complexity_agent import classify_complexity
# from src.agents.analysis_agent import run_simple_analysis
# from src.agents.visualization_agent import run_viz

# __all__ = [
#     'run_clarity',
#     'classify_complexity',
#     'run_simple_analysis',
#     'run_viz',
# ]


__all__ = [
    "run_clarity",
    "classify_complexity",
    "run_simple_analysis",
    "run_viz",
]


def run_clarity(*args, **kwargs):
    from .clarity_agent import run_clarity as _run_clarity
    return _run_clarity(*args, **kwargs)


def classify_complexity(*args, **kwargs):
    from .complexity_agent import classify_complexity as _classify_complexity
    return _classify_complexity(*args, **kwargs)


def run_simple_analysis(*args, **kwargs):
    from .analysis_agent import run_simple_analysis as _run_simple_analysis
    return _run_simple_analysis(*args, **kwargs)


def run_viz(*args, **kwargs):
    from .visualization_agent import run_viz as _run_viz
    return _run_viz(*args, **kwargs)