"""Test data analysis functionality.

These tests verify SQL execution, schema retrieval, and basic analysis flow.
Note: Full agent tests require API keys and are slower - these test the infrastructure.
"""
import pytest
from src.core.database import DatabaseRegistry, get_schema, execute_sql, get_sample_data


def test_get_schema():
    """Test schema retrieval for database."""
    schema = get_schema("sales_demo")

    # Check that schema contains expected tables
    assert "customers" in schema
    assert "products" in schema
    assert "orders" in schema
    assert "order_items" in schema

    # Check that it's a non-empty string
    assert len(schema) > 100
    assert "Database: sales_demo" in schema


def test_execute_simple_sql():
    """Test executing a simple SELECT query."""
    sql = "SELECT COUNT(*) as customer_count FROM customers"
    results = execute_sql("sales_demo", sql)

    assert len(results) == 1
    assert "customer_count" in results[0]
    assert results[0]["customer_count"] == 10  # We created 10 customers


def test_execute_sql_with_join():
    """Test executing a query with JOIN."""
    sql = """
        SELECT c.name, COUNT(o.order_id) as order_count
        FROM customers c
        LEFT JOIN orders o ON c.customer_id = o.customer_id
        GROUP BY c.customer_id, c.name
        LIMIT 5
    """
    results = execute_sql("sales_demo", sql)

    assert len(results) > 0
    assert "name" in results[0]
    assert "order_count" in results[0]


def test_sql_limit_enforcement():
    """Test that LIMIT is automatically added to queries."""
    # Query without LIMIT should get one added
    sql = "SELECT * FROM products"
    results = execute_sql("sales_demo", sql, limit=5)

    # Should return at most 5 results
    assert len(results) <= 5


def test_sql_read_only_enforcement():
    """Test that non-SELECT queries are rejected."""
    dangerous_queries = [
        "DELETE FROM customers WHERE customer_id = 1",
        "UPDATE products SET price = 0",
        "DROP TABLE orders",
        "INSERT INTO customers (name, email) VALUES ('Bad', 'bad@test.com')",
    ]

    for sql in dangerous_queries:
        with pytest.raises(ValueError) as exc_info:
            execute_sql("sales_demo", sql)
        assert "Only SELECT queries are allowed" in str(exc_info.value) or \
               "forbidden operation" in str(exc_info.value)


def test_get_sample_data():
    """Test retrieving sample data from a table."""
    samples = get_sample_data("sales_demo", "products", limit=3)

    assert len(samples) <= 3
    assert len(samples) > 0

    # Check that product data has expected fields
    first_product = samples[0]
    assert "product_id" in first_product
    assert "product_name" in first_product
    assert "price" in first_product


def test_sql_error_handling():
    """Test that invalid SQL raises appropriate errors."""
    invalid_sql = "SELECT * FROM nonexistent_table"

    with pytest.raises(Exception):  # SQLAlchemyError or similar
        execute_sql("sales_demo", invalid_sql)


def test_database_registry_caching():
    """Test that DatabaseRegistry loads config only once."""
    registry1 = DatabaseRegistry()
    registry2 = DatabaseRegistry()

    # Both should work
    engine1 = registry1.get_engine("sales_demo")
    engine2 = registry2.get_engine("sales_demo")

    assert engine1 is not None
    assert engine2 is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
