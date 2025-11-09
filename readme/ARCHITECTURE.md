# Architecture & Design Decisions

This document explains the technical design, implementation choices, and guardrails in the AI Data Analyst system.


## System Architecture

### High-Level Flow

```
User Request (CLI/Web)
    ↓
Orchestrator (src/core/orchestrator.py)
    ↓
┌─────────────────────────────────────────────┐
│ Step 1: Permission Check                    │
│   - DatabaseRegistry.assert_can_access()    │
│   - Raises PermissionError if denied        │
└─────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────┐
│ Step 2: Schema Retrieval                    │
│   - get_schema(db_id, include_metadata=True)│
│   - Returns tables, columns, foreign keys   │
│   - Includes company_info and descriptions  │
└─────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────┐
│ Step 3: Clarity Check                       │
│   - run_clarity(question, schema_summary)   │
│   - Returns: ClarityResult (enough_info,    │
│     message)                                │
│   - Uses structured JSON LLM call           │
└─────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────┐
│ Step 4: Complexity Classification           │
│   - run_complexity(question, schema_summary)│
│   - Returns: ComplexityResult (is_complex,  │
│     reasoning)                              │
│   - Uses structured JSON LLM call           │
└─────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────┐
│ Step 5: Analysis (if simple)                │
│   - run_simple_analysis() - CodeAgent       │
│   - Tools: get_schema_tool, execute_sql_tool│
│   - Returns: AnalysisResult with data       │
│   - Auto SQL correction on errors           │
│   - Validation with guardrails              │
└─────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────┐
│ Step 6: Visualization (if appropriate)      │
│   - run_visualization() - CodeAgent         │
│   - Tools: plot_bar, plot_line, plot_hist   │
│   - Returns: VisualizationResult with paths │
│   - Applies company styling                 │
└─────────────────────────────────────────────┘
    ↓
Return (AnalysisResult, VisualizationResult, clarification)
```

## Why CodeAgent for Analysis & Visualization?

The system uses **smolagents CodeAgent** for analysis and visualization (but not for clarity/complexity). Here's why:

### Advantages of CodeAgent

1. **Native Python Objects in Results**
   - Agent can return Python dicts/lists directly
   - Reduces risk of LLM copying data incorrectly (common hallucination)
   - Can pass Python objects between tools without serialization

2. **Research-Backed Performance**
   - Studies show code-generating LLMs perform better on structured tasks
   - Strong industry push toward coding-capable LLMs (GPT-4, Claude)
   - Code execution provides deterministic error handling

3. **Tool Composition**
   - Natural way to chain: get_schema → execute_sql → process results
   - Built-in error recovery and retry logic
   - Tool logs automatically tracked for debugging

### Why NOT CodeAgent for Clarity/Complexity?

These agents only need simple classification, not multi-step reasoning:
- **Lighter weight**: Direct API calls vs agent framework overhead
- **Faster**: No code generation/execution needed
- **Cheaper**: 300 tokens max vs full agent context
- **Type-safe**: JSON schema enforcement at LLM level



## Key Components



### 1. Database Layer (`src/core/database.py`)

**DatabaseRegistry** - Central configuration and access control:
- Loads from `config/databases.yaml` and `config/users.yaml`
- Lazy loading: Databases connect only when first accessed
- Permission enforcement via `assert_can_access(user_id, db_id)`
- Metadata storage for company context injection

**get_schema()** - Schema introspection:
- Uses SQLAlchemy inspector to get tables, columns, foreign keys
- Optionally includes company_info metadata (name, industry, context)
- Optionally includes table descriptions from config
- Returns formatted string for LLM consumption

**execute_sql()** - Safe SQL execution:
- Only allows SELECT statements (read-only)
- Blocks dangerous patterns (DROP, DELETE, etc.) via regex
- Enforces row limits (default 100, max via LIMIT clause)
- Timeout protection (30 seconds default)


### 2. Tools (`src/tools/`)

**SQL Tools:**
- `get_schema_tool` - Wrapper around `get_schema()`
- `execute_sql_tool` - Wrapper around `execute_sql()` with auto-correction via light weight llm call

**Visualization Tools:**
- `plot_bar_tool` - Creates bar charts
- `plot_line_tool` - Creates line charts
- `plot_histogram_tool` - Creates histograms

All tools are smolagents-compatible and include docstrings for agent discovery.

### 3. Orchestrator (`src/core/orchestrator.py`)

**run_request()** - Main entry point:
- Pure Python flow control (no agent framework)
- Deterministic step execution
- Easy to debug with breakpoints
- Handles all error cases and returns clear messages

**Optional Steps Parameter:**
- Can selectively enable/disable steps: `steps=["analysis", "visualization"]`
- Schema retrieval always runs (required by all agents)
- Useful for testing individual components

## Guardrails System

The system includes multiple layers of validation to prevent hallucination and ensure accuracy:

### 1. Static Data Field Analyzer

**Purpose**: Verify the `data` field in AnalysisResult matches actual one of the SQL result
**Why needed**: LLMs sometimes copy SQL results incorrectly, especially with large datasets

### 2. SQL Query Matching

**Purpose**: Verify agent reports the correct SQL queries it executed
**Why needed**: Transparency - users should see exactly what SQL ran

### 3. LLM as Judge for Summary Validation

**Purpose**: Check if the summary is supported by the actual data
**Why needed**: Catches hallucinations where agent invents insights not in data
**Limitation**: Currently only uses first 5 rows per query (efficiency), see [LIMITATIONS.md](LIMITATIONS.md)

### 4. Retry with Validation Feedback

If validation fails, the orchestrator retries the analysis with explicit error feedback:

## Tool Logging System

All tool executions are logged for debugging and validation:

```python
# src/core/tool_logger.py
{
    "run_id": "run_20250109_103045",
    "timestamp": "2025-01-09T10:30:45",
    "tools": [
        {
            "name": "execute_sql",
            "sql": "SELECT category, SUM(revenue) FROM sales GROUP BY category",
            "result": {
                "data": [...],
                "row_count": 5
            },
            "corrected": false
        }
    ]
}
```

Logs are saved to `logs/runs/{run_id}.json` for analysis.

## Automatic SQL Correction

When SQL queries fail, the system attempts automatic correction:

```python
# src/tools/sql/execute_tool.py
def execute_sql_with_correction(db_id, sql, user_id):
    for attempt in range(max_retries):
        try:
            return execute_sql(db_id, sql)
        except Exception as error:
            schema = get_schema(db_id)

            # Ask LLM to fix the query
            correction = call_llm_for_correction(
                original_sql=sql,
                error_message=str(error),
                schema=schema
            )

            sql = correction["corrected_sql"]
            fix_description = correction["explanation"]

    # Return with correction metadata
    return {
        "data": result,
        "sql_final": sql,
        "sql_original": original_sql,
        "corrected": True,
        "fix_description": fix_description,
        "correction_attempts": attempt + 1
    }
```

**Correction LLM**: Can potentially use lightweight model to minimize cost

## Configuration System

The system uses split YAML configuration for clarity:

```
config/
├── databases.yaml      # DB connections + company metadata
├── users.yaml          # User permissions
├── llm.yaml            # LLM settings (model, temperature)
├── visualization.yaml  # Chart styling
└── config.yaml         # Fallback unified config
```


## Company Context Injection

Database metadata is automatically injected into analysis prompts:

```yaml
# config/databases.yaml
databases:
  sales_demo:
    metadata:
      description: "Demo sales database"
      company_info:
        name: "Demo Retail Company"
        industry: "E-commerce & Retail"
        currency: "USD"
        business_context: "Online retail business selling electronics..."
      tables:
        customers: "Customer information..."
        products: "Product catalog..."
```

The schema summary sent to agents includes this context:
```
Database: sales_demo
Description: Demo sales database

Company Context:
  - Name: Demo Retail Company
  - Industry: E-commerce & Retail
  - Currency: USD
  - Region: North America
  - Business Context: Online retail business selling electronics...

Tables and Columns:
  Table: customers
    Description: Customer information...
    - customer_id: INTEGER (NOT NULL)
    - name: VARCHAR (NOT NULL)
    ...
```

This helps agents:
- Use industry-specific terminology
- Understand business goals
- Provide contextually relevant insights

## File Structure

```
src/
├── agents/                  # AI agents
│   ├── base.py              # Shared utilities (make_llm, get_registry)
│   ├── llm_helpers.py       # Structured JSON utilities
│   ├── agent_prompts.py     # Centralized prompt templates
│   ├── clarity_agent.py     # Structured JSON (ClarityResult)
│   ├── complexity_agent.py  # Structured JSON (ComplexityResult)
│   ├── analysis_agent.py    # CodeAgent with SQL tools
│   └── visualization_agent.py # CodeAgent with plotting tools
├── core/                    # Framework-agnostic core
│   ├── models.py            # Pydantic data contracts
│   ├── database.py          # DatabaseRegistry, execute_sql, get_schema
│   ├── config_loader.py     # Unified config loading
│   ├── plotting.py          # Chart generation (matplotlib)
│   ├── orchestrator.py      # Main flow controller
│   ├── validator.py         # Guardrails (static analyzer)
│   ├── judge.py             # LLM as judge
│   └── tool_logger.py       # Tool execution logging
├── tools/                   # Agent tools
│   ├── sql/
│   │   ├── schema_tool.py   # get_schema_tool
│   │   └── execute_tool.py  # execute_sql_tool (with auto-correction)
│   └── visualization/
│       └── plotting_tools.py # plot_bar_tool, plot_line_tool, plot_histogram_tool
└── cli.py                   # Typer CLI interface
```

## Testing Strategy

**Infrastructure Tests** (tests/):
- Permission system (can user access database?)
- Database operations (schema retrieval, SQL execution)
- Visualization generation (chart creation, file saving)

**Agent Evaluation** (tests/evaluation/):
- Clarity agent: 10 curated test cases
- Complexity agent: 14 curated test cases
- SQL generation: 20 test cases with strict/flexible matching
- All use JSONL datasets for reproducibility



## Security

**SQL Execution Safety:**
- Only SELECT allowed (no modifications)
- Dangerous patterns blocked: DROP, DELETE, INSERT, UPDATE, ALTER, TRUNCATE, EXEC
- Row limits enforced (LIMIT clause added if missing)
- Timeout protection (30 seconds default)
- Regex-based pattern matching (see [LIMITATIONS.md](LIMITATIONS.md) for AST-based improvements)

**Permission Enforcement:**
- All requests check `user_id` against `databases` list in config
- Raises `PermissionError` before any database access
- No role hierarchy (simple inclusion list)

## Future Framework Swap

The architecture makes it easy to swap smolagents for other frameworks:

**To switch to LangGraph:**
1. Replace `src/agents/analysis_agent.py` and `src/agents/visualization_agent.py`
2. Keep same function signatures (return Pydantic models)
3. Keep same tool interfaces (schema, execute_sql, plotting)
4. `src/core/` modules remain completely unchanged
5. Tests continue to pass without modification

**Abstraction layers:**
- Core logic in `src/core/` (no framework dependencies)
- Agent implementations in `src/agents/` (framework-specific)
- Tools in `src/tools/` (framework-compatible wrappers)

This separation ensures the system isn't tightly coupled to any one framework.
