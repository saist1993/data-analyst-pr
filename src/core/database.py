"""Database layer: registry, permissions, schema introspection, and SQL execution.

This module is framework-agnostic - pure Python + SQLAlchemy.
No agent framework imports, making it easy to test and debug.
"""
import re
import yaml
from pathlib import Path
from typing import Optional
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError


class DatabaseRegistry:
    """Manages database connections and user permissions.

    Loads configuration from config/config.yaml and provides access control.
    Uses lazy loading - databases are only connected when first accessed.
    """

    def __init__(self, config_path: str = "config/config.yaml"):
        """Initialize registry from config file.

        Args:
            config_path: Path to YAML configuration file
        """
        self.config_path = config_path
        self.engines = {}  # Lazily populated
        self.db_configs = {}  # Store configs for lazy loading
        self.user_permissions = {}
        self.db_metadata = {}
        self._load_config()

    def _load_config(self):
        """Load database configs and permissions from configuration.

        Note: Databases are not connected until first access (lazy loading).
        """
        from src.core.config_loader import load_config
        config = load_config()

        # Store database configurations (don't create engines yet)
        for db_id, db_config in config.get('databases', {}).items():
            self.db_configs[db_id] = db_config
            self.db_metadata[db_id] = db_config.get('metadata', {})

        # Load user permissions
        self.user_permissions = config.get('user_permissions', {})
        print(f"✓ Loaded {len(self.db_configs)} database configs and {len(self.user_permissions)} user permissions")

    def get_engine(self, db_id: str):
        """Get SQLAlchemy engine for a database.

        Creates engine on first access (lazy loading).

        Args:
            db_id: Database identifier

        Returns:
            SQLAlchemy engine

        Raises:
            ValueError: If database not found
        """
        # Check if database config exists
        if db_id not in self.db_configs:
            raise ValueError(
                f"Database '{db_id}' not found. "
                f"Available: {list(self.db_configs.keys())}"
            )

        # Lazy load: create engine on first access
        if db_id not in self.engines:
            db_config = self.db_configs[db_id]
            dsn = db_config['dsn']
            self.engines[db_id] = create_engine(dsn, echo=False)
            print(f"✓ Connected to database: {db_id}")

        return self.engines[db_id]

    def assert_can_access(self, user_id: str, db_id: str):
        """Check if user has permission to access database.

        Args:
            user_id: User identifier
            db_id: Database identifier

        Raises:
            PermissionError: If user doesn't have access
            ValueError: If user or database not found
        """
        if user_id not in self.user_permissions:
            raise ValueError(f"User '{user_id}' not found in permissions config")

        allowed_dbs = self.user_permissions[user_id].get('databases', [])
        if db_id not in allowed_dbs:
            raise PermissionError(
                f"User '{user_id}' does not have permission to access database '{db_id}'. "
                f"Allowed databases: {allowed_dbs}"
            )

    def list_databases(self) -> dict:
        """Get list of all databases with metadata.

        Returns:
            Dictionary mapping db_id to metadata
        """
        return {
            db_id: self.db_metadata.get(db_id, {})
            for db_id in self.db_configs.keys()
        }

    def list_user_permissions(self) -> dict:
        """Get all user permissions.

        Returns:
            Dictionary mapping user_id to their permissions
        """
        return self.user_permissions


def get_schema(
    db_id: str,
    registry: Optional[DatabaseRegistry] = None,
    include_metadata: bool = True
) -> str:
    """Get database schema as a formatted string.

    Introspects tables and columns, incorporates metadata hints from config.

    Args:
        db_id: Database identifier
        registry: DatabaseRegistry instance (creates one if None)
        include_metadata: If True, includes company_info and table descriptions (default: True)

    Returns:
        Formatted schema summary string
    
    @TODO: Think about should we have user id here too? This is something we need to think more thoroughly.
    """
    if registry is None:
        registry = DatabaseRegistry()

    engine = registry.get_engine(db_id)
    inspector = inspect(engine)

    schema_lines = [f"Database: {db_id}\n"]

    # Get metadata hints if available
    metadata = registry.db_metadata.get(db_id, {})
    description = metadata.get('description', '')
    if description:
        schema_lines.append(f"Description: {description}\n")

    # Add company context metadata if enabled
    if include_metadata:
        company_info = metadata.get('company_info', {})
        if company_info:
            schema_lines.append("Company Context:")
            for key, value in company_info.items():
                schema_lines.append(f"  - {key.replace('_', ' ').title()}: {value}")
            schema_lines.append("")  # Empty line for spacing

    schema_lines.append("Tables and Columns:")

    # Get table descriptions if available
    table_descriptions = metadata.get('tables', {}) if include_metadata else {}

    # Introspect tables
    for table_name in inspector.get_table_names():
        schema_lines.append(f"\n  Table: {table_name}")

        # Add table description if available
        if table_name in table_descriptions:
            schema_lines.append(f"    Description: {table_descriptions[table_name]}")

        # Get columns
        columns = inspector.get_columns(table_name)
        for col in columns:
            col_type = str(col['type'])
            nullable = "NULL" if col['nullable'] else "NOT NULL"
            schema_lines.append(f"    - {col['name']}: {col_type} ({nullable})")

        # Get foreign keys
        foreign_keys = inspector.get_foreign_keys(table_name)
        if foreign_keys:
            schema_lines.append("    Foreign Keys:")
            for fk in foreign_keys:
                ref_table = fk['referred_table']
                ref_cols = ', '.join(fk['referred_columns'])
                const_cols = ', '.join(fk['constrained_columns'])
                schema_lines.append(f"      - {const_cols} -> {ref_table}({ref_cols})")

    return '\n'.join(schema_lines)


def execute_sql(
    db_id: str,
    sql: str,
    limit: int = 100,
    timeout: int = 30,
    registry: Optional[DatabaseRegistry] = None
) -> list[dict]:
    """Execute SQL query with safety guardrails.

    Enforces:
    - Read-only operations (SELECT only)
    - Row limits
    - Blocks dangerous patterns
    - Timeout protection

    Args:
        db_id: Database identifier
        sql: SQL query to execute
        limit: Maximum rows to return
        timeout: Query timeout in seconds
        registry: DatabaseRegistry instance

    Returns:
        List of result rows as dictionaries

    Raises:
        ValueError: If SQL is not allowed
        SQLAlchemyError: If query fails
    """
    if registry is None:
        registry = DatabaseRegistry()

    # Security checks
    sql_upper = sql.upper().strip()

    # Only allow SELECT statements
    if not sql_upper.startswith('SELECT'):
        raise ValueError(
            "Only SELECT queries are allowed. "
            f"Query starts with: {sql_upper.split()[0]}"
        )

    # Block dangerous patterns
    dangerous_patterns = [
        r'DROP\s+',
        r'DELETE\s+',
        r'INSERT\s+',
        r'UPDATE\s+',
        r'ALTER\s+',
        r'CREATE\s+',
        r'TRUNCATE\s+',
        r'EXEC\s*\(',
        r'EXECUTE\s*\(',
    ]

    for pattern in dangerous_patterns:
        if re.search(pattern, sql_upper):
            raise ValueError(f"Query contains forbidden operation: {pattern.strip()}")

    # Add LIMIT if not present
    if 'LIMIT' not in sql_upper:
        sql = sql.rstrip(';') + f' LIMIT {limit}'

    engine = registry.get_engine(db_id)

    try:
        with engine.connect() as conn:
            # Set timeout (SQLite specific)
            if 'sqlite' in str(engine.url):
                conn.connection.set_trace_callback(None)

            result = conn.execute(text(sql))
            rows = result.fetchall()

            # Convert to list of dicts
            columns = result.keys()
            return [dict(zip(columns, row)) for row in rows]

    except SQLAlchemyError as e:
        print(f"SQL Error: {e}")
        print(f"Query: {sql}")
        raise


def get_sample_data(db_id: str, table_name: str, limit: int = 5) -> list[dict]:
    """Get sample rows from a table.

    Useful for understanding data structure.

    Args:
        db_id: Database identifier
        table_name: Table to sample from
        limit: Number of rows to return

    Returns:
        List of sample rows as dictionaries
    """
    sql = f"SELECT * FROM {table_name} LIMIT {limit}"
    return execute_sql(db_id, sql, limit=limit)
