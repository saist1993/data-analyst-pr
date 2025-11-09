"""Test user permissions and access control.

These tests verify that the permission system works correctly.
"""
import pytest
from src.core.database import DatabaseRegistry


def test_valid_user_can_access_allowed_database():
    """Test that a user with permission can access their allowed database."""
    registry = DatabaseRegistry()

    # Alice should have access to sales_demo
    try:
        registry.assert_can_access("alice", "sales_demo")
        # If no exception, test passes
        assert True
    except PermissionError:
        pytest.fail("Alice should have access to sales_demo")


def test_user_cannot_access_unauthorized_database():
    """Test that a user cannot access a database they don't have permission for."""
    registry = DatabaseRegistry()

    # restricted_user has no databases in their permission list
    with pytest.raises(PermissionError) as exc_info:
        registry.assert_can_access("restricted_user", "sales_demo")

    assert "does not have permission" in str(exc_info.value)


def test_invalid_user_raises_error():
    """Test that an invalid user ID raises an error."""
    registry = DatabaseRegistry()

    with pytest.raises(ValueError) as exc_info:
        registry.assert_can_access("nonexistent_user", "sales_demo")

    assert "not found" in str(exc_info.value)


def test_multiple_users_with_access():
    """Test that multiple users can access the same database."""
    registry = DatabaseRegistry()

    # Both alice and bob should have access to sales_demo
    try:
        registry.assert_can_access("alice", "sales_demo")
        registry.assert_can_access("bob", "sales_demo")
        assert True
    except PermissionError as e:
        pytest.fail(f"Both alice and bob should have access: {e}")


def test_list_user_permissions():
    """Test that we can retrieve user permissions."""
    registry = DatabaseRegistry()

    permissions = registry.list_user_permissions()

    assert "alice" in permissions
    assert "bob" in permissions
    assert "restricted_user" in permissions

    # Check alice's permissions
    assert "sales_demo" in permissions["alice"]["databases"]

    # Check restricted_user has no databases
    assert len(permissions["restricted_user"]["databases"]) == 0


def test_list_databases():
    """Test that we can list all databases."""
    registry = DatabaseRegistry()

    databases = registry.list_databases()

    assert "sales_demo" in databases
    assert isinstance(databases["sales_demo"], dict)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
