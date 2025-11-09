"""Visualization layer: chart generation in company style.

Framework-agnostic plotting functions using matplotlib.
All functions take plain data and return image paths.
"""
import matplotlib.pyplot as plt
import matplotlib
import yaml
from pathlib import Path
from datetime import datetime
from typing import Optional


def _load_style_config() -> dict:
    """Load visualization style configuration."""
    from src.core.config_loader import load_config

    try:
        config = load_config()
    except Exception:
        # Return defaults if config not found
        return {
            'figure_width': 10,
            'figure_height': 6,
            'dpi': 150,
            'facecolor': 'white',
            'plot_facecolor': '#f8f9fa',
            'grid_enabled': True,
            'grid_alpha': 0.3,
            'title_size': 13,
            'title_weight': 'bold',
            'label_size': 11,
            'tick_size': 10,
            'legend_size': 10,
            'line_width': 2,
            'bar_edge_width': 0.5,
            'bar_alpha': 0.8,
            'colors': ['#2E86AB', '#A23B72', '#F18F01', '#C73E1D', '#6A994E', '#9D4EDD'],
            'company_name': '',
            'logo_path': '',
            'add_watermark': False,
        }

    return config.get('visualization', {}).get('style', {})


# Load style configuration
_STYLE = _load_style_config()

# Set company style defaults from config
matplotlib.rcParams.update({
    'figure.figsize': (_STYLE.get('figure_width', 10), _STYLE.get('figure_height', 6)),
    'axes.grid': _STYLE.get('grid_enabled', True),
    'grid.alpha': _STYLE.get('grid_alpha', 0.3),
    'axes.labelsize': _STYLE.get('label_size', 11),
    'axes.titlesize': _STYLE.get('title_size', 13),
    'axes.titleweight': _STYLE.get('title_weight', 'bold'),
    'xtick.labelsize': _STYLE.get('tick_size', 10),
    'ytick.labelsize': _STYLE.get('tick_size', 10),
    'legend.fontsize': _STYLE.get('legend_size', 10),
    'lines.linewidth': _STYLE.get('line_width', 2),
    'axes.facecolor': _STYLE.get('plot_facecolor', '#f8f9fa'),
    'figure.facecolor': _STYLE.get('facecolor', 'white'),
})

# Company color palette from config
COLORS = _STYLE.get('colors', ['#2E86AB', '#A23B72', '#F18F01', '#C73E1D', '#6A994E', '#9D4EDD'])


def _ensure_plots_dir():
    """Ensure plots directory exists."""
    Path('plots').mkdir(exist_ok=True)


def _generate_filename(chart_type: str) -> str:
    """Generate unique filename with timestamp.

    Args:
        chart_type: Type of chart (bar, line, histogram, etc.)

    Returns:
        File path as string
    """
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f"plots/{chart_type}_{timestamp}.png"
    return filename


def _add_branding(fig, ax):
    """Add company branding to the chart if configured.

    Args:
        fig: Matplotlib figure
        ax: Matplotlib axes
    """
    if _STYLE.get('add_watermark') and _STYLE.get('company_name'):
        # Add watermark text in bottom right corner
        fig.text(
            0.99, 0.01,
            _STYLE['company_name'],
            ha='right',
            va='bottom',
            fontsize=8,
            color='gray',
            alpha=0.5
        )

    # Add logo if configured
    if _STYLE.get('logo_path') and Path(_STYLE['logo_path']).exists():
        try:
            from matplotlib.offsetbox import OffsetImage, AnnotationBbox
            import matplotlib.image as mpimg

            logo = mpimg.imread(_STYLE['logo_path'])
            imagebox = OffsetImage(logo, zoom=0.1)
            ab = AnnotationBbox(
                imagebox,
                (0.98, 0.98),
                xycoords='axes fraction',
                frameon=False,
                box_alignment=(1, 1)
            )
            ax.add_artist(ab)
        except Exception as e:
            print(f"Warning: Could not add logo: {e}")


def plot_bar(
    data: list[dict],
    x: str,
    y: str,
    title: str = "Bar Chart",
    xlabel: Optional[str] = None,
    ylabel: Optional[str] = None
) -> str:
    """Create a bar chart.

    Args:
        data: List of dictionaries containing the data
        x: Key name for x-axis values
        y: Key name for y-axis values
        title: Chart title
        xlabel: X-axis label (defaults to x key name)
        ylabel: Y-axis label (defaults to y key name)

    Returns:
        Path to saved image file
    """
    _ensure_plots_dir()

    # Extract data
    x_values = [str(row[x]) for row in data]
    y_values = [float(row[y]) for row in data]

    # Create figure
    fig, ax = plt.subplots()
    bars = ax.bar(
        x_values, y_values,
        color=COLORS[0],
        alpha=_STYLE.get('bar_alpha', 0.8),
        edgecolor='black',
        linewidth=_STYLE.get('bar_edge_width', 0.5)
    )

    # Add value labels on bars
    for bar in bars:
        height = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2.,
            height,
            f'{height:.1f}',
            ha='center',
            va='bottom',
            fontsize=9
        )

    # Labels and title
    ax.set_xlabel(xlabel or x.replace('_', ' ').title())
    ax.set_ylabel(ylabel or y.replace('_', ' ').title())
    ax.set_title(title)

    # Rotate x-axis labels if too many
    if len(x_values) > 5:
        plt.xticks(rotation=45, ha='right')

    plt.tight_layout()

    # Add branding if configured
    _add_branding(fig, ax)

    # Save
    filename = _generate_filename('bar')
    plt.savefig(filename, dpi=_STYLE.get('dpi', 150), bbox_inches='tight')
    plt.close()

    print(f"✓ Bar chart saved: {filename}")
    return filename


def plot_line(
    data: list[dict],
    x: str,
    y: str,
    title: str = "Line Chart",
    xlabel: Optional[str] = None,
    ylabel: Optional[str] = None,
    show_points: bool = True
) -> str:
    """Create a line chart.

    Args:
        data: List of dictionaries containing the data
        x: Key name for x-axis values
        y: Key name for y-axis values
        title: Chart title
        xlabel: X-axis label
        ylabel: Y-axis label
        show_points: Whether to show markers at data points

    Returns:
        Path to saved image file
    """
    _ensure_plots_dir()

    # Extract data
    x_values = [str(row[x]) for row in data]
    y_values = [float(row[y]) for row in data]

    # Create figure
    fig, ax = plt.subplots()
    marker = 'o' if show_points else None
    ax.plot(
        x_values, y_values,
        marker=marker,
        color=COLORS[0],
        linewidth=_STYLE.get('line_width', 2) * 1.25,
        markersize=8
    )

    # Labels and title
    ax.set_xlabel(xlabel or x.replace('_', ' ').title())
    ax.set_ylabel(ylabel or y.replace('_', ' ').title())
    ax.set_title(title)

    # Rotate x-axis labels if needed
    if len(x_values) > 8:
        plt.xticks(rotation=45, ha='right')

    plt.tight_layout()

    # Add branding if configured
    _add_branding(fig, ax)

    # Save
    filename = _generate_filename('line')
    plt.savefig(filename, dpi=_STYLE.get('dpi', 150), bbox_inches='tight')
    plt.close()

    print(f"✓ Line chart saved: {filename}")
    return filename


def plot_histogram(
    data: list[dict],
    column: str,
    title: str = "Histogram",
    xlabel: Optional[str] = None,
    bins: int = 20
) -> str:
    """Create a histogram.

    Args:
        data: List of dictionaries containing the data
        column: Key name for values to histogram
        title: Chart title
        xlabel: X-axis label
        bins: Number of bins

    Returns:
        Path to saved image file
    """
    _ensure_plots_dir()

    # Extract data
    values = [float(row[column]) for row in data]

    # Create figure
    fig, ax = plt.subplots()
    n, bins_edges, patches = ax.hist(
        values,
        bins=bins,
        color=COLORS[0],
        alpha=_STYLE.get('bar_alpha', 0.8) * 0.875,
        edgecolor='black',
        linewidth=_STYLE.get('bar_edge_width', 0.5)
    )

    # Labels and title
    ax.set_xlabel(xlabel or column.replace('_', ' ').title())
    ax.set_ylabel('Frequency')
    ax.set_title(title)

    # Add statistics
    mean_val = sum(values) / len(values)
    ax.axvline(mean_val, color='red', linestyle='--', linewidth=2, label=f'Mean: {mean_val:.2f}')
    ax.legend()

    plt.tight_layout()

    # Add branding if configured
    _add_branding(fig, ax)

    # Save
    filename = _generate_filename('histogram')
    plt.savefig(filename, dpi=_STYLE.get('dpi', 150), bbox_inches='tight')
    plt.close()

    print(f"✓ Histogram saved: {filename}")
    return filename


def plot_multi_bar(
    data: list[dict],
    x: str,
    y_columns: list[str],
    title: str = "Grouped Bar Chart",
    xlabel: Optional[str] = None,
    ylabel: Optional[str] = None
) -> str:
    """Create a grouped bar chart with multiple y columns.

    Args:
        data: List of dictionaries containing the data
        x: Key name for x-axis (categorical)
        y_columns: List of key names for y-axis values
        title: Chart title
        xlabel: X-axis label
        ylabel: Y-axis label

    Returns:
        Path to saved image file
    """
    _ensure_plots_dir()

    import numpy as np

    # Extract data
    x_values = [str(row[x]) for row in data]
    n_groups = len(x_values)
    n_bars = len(y_columns)

    # Create figure
    fig, ax = plt.subplots()

    # Set bar positions
    bar_width = 0.8 / n_bars
    indices = np.arange(n_groups)

    # Plot each y column
    for i, y_col in enumerate(y_columns):
        y_values = [float(row[y_col]) for row in data]
        offset = (i - n_bars / 2) * bar_width + bar_width / 2
        ax.bar(
            indices + offset,
            y_values,
            bar_width,
            label=y_col.replace('_', ' ').title(),
            color=COLORS[i % len(COLORS)],
            alpha=0.8,
            edgecolor='black',
            linewidth=0.5
        )

    # Labels and title
    ax.set_xlabel(xlabel or x.replace('_', ' ').title())
    ax.set_ylabel(ylabel or 'Values')
    ax.set_title(title)
    ax.set_xticks(indices)
    ax.set_xticklabels(x_values, rotation=45, ha='right')
    ax.legend()

    plt.tight_layout()

    # Add branding if configured
    _add_branding(fig, ax)

    # Save
    filename = _generate_filename('multi_bar')
    plt.savefig(filename, dpi=_STYLE.get('dpi', 150), bbox_inches='tight')
    plt.close()

    print(f"✓ Multi-bar chart saved: {filename}")
    return filename
