"""SQL schema tool for agents.

Provides database schema information to analysis agents.
"""
from smolagents import tool

from src.agents.base import get_registry
from src.core.database import get_schema
from src.core.tool_logger import log_tool_execution


@tool
def get_schema_tool(db_id: str) -> str:
    """Get database schema showing all tables and columns.

    Args:
        db_id: Database identifier (e.g., 'sales_demo')

    Returns:
        Formatted schema string
    """
    registry = get_registry()
    schema = get_schema(db_id, registry)

    # Log tool execution
    log_tool_execution(
        tool_name="get_schema_tool",
        inputs={"db_id": db_id},
        outputs={"schema_length": len(schema)}
    )

    return schema
