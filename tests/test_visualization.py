"""Test visualization functionality.

These tests verify chart creation and file output.
"""
import pytest
from pathlib import Path
from src.core import plotting


@pytest.fixture
def sample_data():
    """Sample data for testing charts."""
    return [
        {"category": "Electronics", "sales": 15000},
        {"category": "Furniture", "sales": 8500},
        {"category": "Office Supplies", "sales": 12000},
        {"category": "Accessories", "sales": 5500},
    ]


@pytest.fixture
def numeric_data():
    """Numeric data for histogram testing."""
    return [
        {"price": 29.99},
        {"price": 149.99},
        {"price": 299.99},
        {"price": 12.99},
        {"price": 399.99},
        {"price": 49.99},
        {"price": 179.99},
        {"price": 89.99},
    ]


def test_plot_bar_creates_file(sample_data):
    """Test that bar chart is created and saved."""
    path = plotting.plot_bar(
        sample_data,
        x="category",
        y="sales",
        title="Sales by Category"
    )

    # Check file exists
    assert Path(path).exists()
    assert path.endswith('.png')
    assert 'bar_' in path

    # Cleanup
    Path(path).unlink()


def test_plot_line_creates_file(sample_data):
    """Test that line chart is created and saved."""
    path = plotting.plot_line(
        sample_data,
        x="category",
        y="sales",
        title="Sales Trend"
    )

    # Check file exists
    assert Path(path).exists()
    assert path.endswith('.png')
    assert 'line_' in path

    # Cleanup
    Path(path).unlink()


def test_plot_histogram_creates_file(numeric_data):
    """Test that histogram is created and saved."""
    path = plotting.plot_histogram(
        numeric_data,
        column="price",
        title="Price Distribution",
        bins=5
    )

    # Check file exists
    assert Path(path).exists()
    assert path.endswith('.png')
    assert 'histogram_' in path

    # Cleanup
    Path(path).unlink()


def test_plot_bar_with_custom_labels(sample_data):
    """Test bar chart with custom axis labels."""
    path = plotting.plot_bar(
        sample_data,
        x="category",
        y="sales",
        title="Custom Labels Test",
        xlabel="Product Category",
        ylabel="Total Sales ($)"
    )

    assert Path(path).exists()

    # Cleanup
    Path(path).unlink()


def test_plot_multi_bar_creates_file():
    """Test multi-bar chart creation."""
    data = [
        {"month": "Jan", "product_a": 100, "product_b": 150},
        {"month": "Feb", "product_a": 120, "product_b": 140},
        {"month": "Mar", "product_a": 110, "product_b": 160},
    ]

    path = plotting.plot_multi_bar(
        data,
        x="month",
        y_columns=["product_a", "product_b"],
        title="Product Comparison"
    )

    assert Path(path).exists()
    assert 'multi_bar_' in path

    # Cleanup
    Path(path).unlink()


def test_plots_directory_created():
    """Test that plots directory is created if it doesn't exist."""
    # The plotting functions should create the directory
    data = [{"x": "A", "y": 10}]
    path = plotting.plot_bar(data, "x", "y", "Test")

    assert Path("plots").exists()
    assert Path("plots").is_dir()

    # Cleanup
    Path(path).unlink()


def test_plot_with_many_categories():
    """Test plotting with many categories (should rotate labels)."""
    data = [
        {"product": f"Product_{i}", "value": i * 10}
        for i in range(15)
    ]

    path = plotting.plot_bar(
        data,
        x="product",
        y="value",
        title="Many Categories Test"
    )

    assert Path(path).exists()

    # Cleanup
    Path(path).unlink()


def test_unique_filenames():
    """Test that multiple charts get unique filenames."""
    import time
    data = [{"x": "A", "y": 10}]

    path1 = plotting.plot_bar(data, "x", "y", "Chart 1")
    time.sleep(1)  # Ensure different timestamp
    path2 = plotting.plot_bar(data, "x", "y", "Chart 2")

    # Paths should be different (different timestamps)
    assert path1 != path2
    assert Path(path1).exists()
    assert Path(path2).exists()

    # Cleanup
    Path(path1).unlink()
    Path(path2).unlink()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
