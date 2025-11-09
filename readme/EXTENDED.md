# Extended Documentation

This document provides detailed CLI reference, configuration options, and troubleshooting guide for the AI Data Analyst system.

## Table of Contents

1. [Detailed CLI Commands](#detailed-cli-commands)
2. [Database Descriptions](#database-descriptions)
3. [Configuration Guide](#configuration-guide)
4. [Advanced Features](#advanced-features)
5. [Troubleshooting](#troubleshooting)
6. [Development History](#development-history)

## Detailed CLI Commands

All commands use the pattern: `uv run python -m src.cli <command> [options]`

### 1. analyze - Main Analysis Command

Analyzes a question using AI agents and returns insights with optional visualizations.

```bash
uv run python -m src.cli analyze "Your question here" [OPTIONS]
```

**Options:**
- `--user TEXT` - User ID (default: "alice")
- `--database TEXT` - Database ID (default: "sales_demo")
- `--hide-sql` - Don't show SQL queries in output
- `--show-data` - Display raw data table (first 10 rows)
- `--steps TEXT` - Comma-separated list of steps to run (advanced)

**Examples:**

```bash
# Basic analysis
uv run python -m src.cli analyze "What are the top 5 products by revenue?"

# Specify user and database
uv run python -m src.cli analyze "Show me top 5 customers by revenue" \
    --user alice \
    --database sales_demo

# Hide SQL queries from output (cleaner for end users)
uv run python -m src.cli analyze "What is the average order value?" --hide-sql

# Show data preview table
uv run python -m src.cli analyze "List all products" --show-data

# Run only specific steps (advanced debugging)
uv run python -m src.cli analyze "Customer count" --steps "permission_check,analysis"
```

**What Happens Automatically:**
1. ✅ Permission check (user can access database?)
2. ✅ Schema retrieval (get tables/columns/metadata)
3. ✅ Clarity validation (can we answer this?)
4. ✅ Complexity classification (simple vs complex)
5. ✅ SQL generation and execution (with auto-correction)
6. ✅ Data validation (guardrails check for hallucination)
7. ✅ Visualization creation (if appropriate)
8. ✅ Company styling applied to charts

**Output Format:**
```
Question: What are the top 5 products by revenue?

Summary:
The top 5 products by revenue are...
[AI-generated summary]

SQL Queries Executed:
1. SELECT p.name, SUM(oi.quantity * oi.unit_price) as revenue
   FROM products p
   JOIN order_items oi ON p.product_id = oi.product_id
   GROUP BY p.product_id, p.name
   ORDER BY revenue DESC
   LIMIT 5

Data: [First 10 rows shown if --show-data]

Visualization: plots/bar_20250109_103045.png
```

### 2. list-databases - Show All Databases

Lists all configured databases with their descriptions and metadata.

```bash
uv run python -m src.cli list-databases
```

**Output:**
```
Available Databases:
────────────────────

📊 sales_demo
   Demo sales database with customers, products, orders, and order items
   Company: Demo Retail Company
   Industry: E-commerce & Retail

🎵 chinook
   Digital media store database with music tracks, albums, artists (3503 tracks)
   Company: Chinook Digital Music Store
   Industry: Digital Media & Entertainment

📀 sakila
   DVD rental store database with films, actors, customers, and rentals (16044 rentals)
   Company: Sakila DVD Rentals
   Industry: Entertainment & Video Rental

📦 northwind
   Small business ERP database with customers, orders, products, and suppliers (830 orders)
   Company: Northwind Traders
   Industry: Import/Export & Wholesale
```

### 3. list-users - Show User Permissions

Displays all users and which databases they can access.

```bash
uv run python -m src.cli list-users
```

**Output:**
```
User Permissions:
─────────────────

👤 alice
   Databases: sales_demo, chinook, sakila, northwind

👤 bob
   Databases: sales_demo, chinook

👤 admin
   Databases: sales_demo, chinook, sakila, northwind

👤 restricted_user
   Databases: (none)
```

### 4. schema - View Database Schema

Shows detailed schema information for a database.

```bash
uv run python -m src.cli schema <database_id>
```

**Example:**
```bash
uv run python -m src.cli schema sales_demo
```

**Output:**
```
Database: sales_demo
Description: Demo sales database with customers, products, orders, and order items

Company Context:
  - Name: Demo Retail Company
  - Industry: E-commerce & Retail
  - Data Period: 2023-2024
  - Currency: USD
  - Region: North America
  - Business Context: Online retail business selling electronics and accessories...

Tables and Columns:

  Table: customers
    Description: Customer information including name, email, city, country
    - customer_id: INTEGER (NOT NULL)
    - name: VARCHAR (NOT NULL)
    - email: VARCHAR (NULL)
    - city: VARCHAR (NULL)
    - country: VARCHAR (NULL)

  Table: products
    Description: Product catalog with prices and stock
    - product_id: INTEGER (NOT NULL)
    - name: VARCHAR (NOT NULL)
    - price: DECIMAL (NOT NULL)
    - stock_quantity: INTEGER (NULL)

  [Additional tables...]
```

### 5. visualize - Create Standalone Visualizations

Creates charts from JSON data files without running analysis.

```bash
uv run python -m src.cli visualize <json_file> [OPTIONS]
```

**Options:**
- `--type TEXT` - Chart type: bar, line, histogram (default: auto-detect from JSON)
- `--x TEXT` - X-axis column name (for raw data files)
- `--y TEXT` - Y-axis column name (for raw data files)
- `--title TEXT` - Chart title (optional)

**Example 1: From Analysis Result**
```bash
# Use analysis result JSON (includes chart_type, x_column, y_column)
uv run python -m src.cli visualize examples/sample_analysis_result.json
```

**Example 2: From Raw Data**
```bash
# Provide chart specifications manually
uv run python -m src.cli visualize data.json \
    --type bar \
    --x category \
    --y revenue \
    --title "Revenue by Category"
```

**Example 3: Line Chart**
```bash
uv run python -m src.cli visualize sales_data.json \
    --type line \
    --x month \
    --y revenue \
    --title "Monthly Revenue Trend"
```

**Example 4: Histogram**
```bash
uv run python -m src.cli visualize orders.json \
    --type histogram \
    --x order_amount
```

**Input JSON Format (Raw Data):**
```json
{
  "data": [
    {"category": "Electronics", "revenue": 15000},
    {"category": "Clothing", "revenue": 8000},
    {"category": "Books", "revenue": 3000}
  ]
}
```

**Input JSON Format (Analysis Result):**
```json
{
  "question": "What are sales by category?",
  "summary": "...",
  "sql_queries": ["SELECT ..."],
  "chart_type": "bar",
  "x_column": "category",
  "y_column": "revenue",
  "data": [...]
}
```

### 6. test - System Verification

Runs a quick system test to verify all components work.

```bash
uv run python -m src.cli test
```

**What it tests:**
1. ✅ Configuration loads correctly
2. ✅ Database connection works
3. ✅ Schema retrieval functions
4. ✅ SQL execution works
5. ✅ Permissions are enforced
6. ✅ Chart generation works

**Output:**
```
Running system tests...

✓ Configuration loaded
✓ Database connection successful
✓ Schema retrieval works
✓ SQL execution works
✓ Permissions enforced
✓ Chart generation works

All tests passed! System is ready.
```

## Database Descriptions

### 1. sales_demo (Custom Demo)

**Size**: 20KB
**Tables**: 4
**Records**: ~40 orders

**Schema:**
- `customers` (20 rows) - Customer information (name, email, city, country)
- `products` (15 rows) - Product catalog (name, price, stock_quantity)
- `orders` (40 rows) - Customer orders (customer_id, order_date, total_amount)
- `order_items` (80+ rows) - Individual items within orders (order_id, product_id, quantity, unit_price)

**Example Questions:**
- "How many customers are there?"
- "What is the total revenue?"
- "What are the top 5 products by revenue?"
- "Show me total sales by product category"
- "Which customers have placed the most orders?"

**Business Context:**
- Company: Demo Retail Company
- Industry: E-commerce & Retail
- Data Period: 2023-2024
- Currency: USD
- Region: North America

### 2. chinook (Digital Music Store)

**Size**: 864KB
**Tables**: 11
**Records**: 3,503 tracks, 412 invoices, 59 customers

**Schema:**
- `artists` (275) - Recording artists and bands
- `albums` (347) - Music albums with titles
- `tracks` (3,503) - Individual music tracks with duration and pricing
- `customers` (59) - Customer information with support representatives
- `invoices` (412) - Customer purchase invoices
- `invoice_items` (2,240) - Line items for each invoice
- `employees` (8) - Store employees with hierarchical structure
- `genres` (25) - Music genre categorization
- `media_types` (5) - Audio file formats (MPEG, AAC, etc.)
- `playlists` (18) - User-created playlists
- `playlist_track` (8,715) - Tracks included in each playlist

**Example Questions:**
- "What are the top 5 best-selling artists?"
- "Show me revenue by genre"
- "Which customers have spent the most?"
- "What are the most popular playlists?"
- "Which employee has the highest sales?"

**Business Context:**
- Company: Chinook Digital Music Store
- Industry: Digital Media & Entertainment
- Standard sample database for ORM demos

### 3. sakila (DVD Rental Store)

**Size**: 5.6MB
**Tables**: 16
**Records**: 1,000 films, 16,044 rentals, 599 customers

**Schema:**
- `film` (1,000) - Films available for rent with ratings and descriptions
- `actor` (200) - Film actors
- `customer` (599) - Customer information and rental history
- `rental` (16,044) - Rental transactions with dates and return info
- `payment` (14,596) - Customer payments for rentals
- `inventory` (4,581) - Physical inventory items in each store
- `staff` (2) - Store staff and managers
- `store` (2) - Store locations
- `category` (16) - Film categories (Action, Comedy, Drama, etc.)
- `film_actor` - Many-to-many relationship between films and actors
- `film_category` - Film categorization
- `address`, `city`, `country` - Geographic data
- `language` - Film language information

**Example Questions:**
- "What are the most rented films?"
- "Show me revenue by store location"
- "Which actors appear in the most films?"
- "What are the most popular film categories?"
- "Which customers have the most overdue rentals?"

**Business Context:**
- Company: Sakila DVD Rentals
- Industry: Entertainment & Video Rental
- Standard schema for tutorials and documentation

### 4. northwind (Import/Export Business)

**Size**: 284KB
**Tables**: 13
**Records**: 830 orders, 91 customers, 77 products

**Schema:**
- `Customer` (91) - Customer companies with contact information
- `Order` (830) - Customer orders with dates and shipping details
- `OrderDetail` - Order line items with products and quantities
- `Product` (77) - Products with pricing, stock levels, and supplier info
- `Employee` - Company employees with roles and territories
- `Supplier` - Product suppliers with contact information
- `Shipper` - Shipping companies
- `Category` - Product categories
- `Region`, `Territory` - Geographic regions and sales territories
- `CustomerDemographic`, `CustomerCustomerDemo` - Customer demographic data
- `EmployeeTerritory` - Employee territory assignments

**Example Questions:**
- "What are total sales by category?"
- "Show me the top 10 customers by revenue"
- "Which products are most profitable?"
- "What is the average order value by region?"
- "Which suppliers provide the most products?"

**Business Context:**
- Company: Northwind Traders
- Industry: Import/Export & Wholesale
- Classic Microsoft Access sample database

## Configuration Guide

### LLM Settings (`config/llm.yaml`)

```yaml
llm:
  provider: "openrouter"
  model: "openrouter/openai/gpt-4o"  # Main analysis model
  temperature: 0.0                    # 0 for deterministic results
  max_tokens: 2000
  # Optional: Set API key here (not recommended for production)
  # api_key: "sk-or-v1-..."
```

**Supported Models (via OpenRouter):**
- `openrouter/openai/gpt-4o` (recommended - best quality)
- `openrouter/openai/gpt-4-turbo`
- `openrouter/openai/gpt-3.5-turbo` (faster, cheaper)
- `openrouter/anthropic/claude-3-5-sonnet`
- `openrouter/google/gemini-pro`

See [OpenRouter docs](https://openrouter.ai/docs) for full list.

### Visualization Settings (`config/visualization.yaml`)

```yaml
visualization:
  style:
    # Figure dimensions
    figure_width: 10
    figure_height: 6
    dpi: 150

    # Color palette (used in order for data series)
    colors:
      - "#2E86AB"  # Primary blue
      - "#A23B72"  # Magenta
      - "#F18F01"  # Orange
      - "#C73E1D"  # Red
      - "#6A994E"  # Green
      - "#9D4EDD"  # Purple

    # Grid and styling
    grid_enabled: true
    grid_alpha: 0.3
    line_width: 2
    bar_alpha: 0.8

    # Font sizes
    title_size: 13
    label_size: 11
    tick_size: 10

    # Optional branding
    company_name: "Your Company"
    logo_path: "assets/logo.png"  # Optional logo
    add_watermark: true            # Add company name to charts
```

All charts automatically use these settings. No code changes needed to apply new styles.

### SQL Error Correction (`config/llm.yaml`)

```yaml
sql_execution:
  max_retries: 3                    # Number of correction attempts
  correction_model: "gpt-3.5-turbo" # Lightweight model for corrections
  correction_temperature: 0.1       # Low temperature for accuracy
```

**How it works:**
1. SQL query fails with error
2. System captures error message
3. Fetches database schema
4. Sends to LLM: "Fix this query: {sql}, Error: {error}, Schema: {schema}"
5. LLM returns corrected SQL with explanation
6. Retries up to `max_retries` times
7. Returns correction metadata with result

**Example Output:**
```json
{
  "data": [...],
  "sql_final": "SELECT * FROM customers LIMIT 10",
  "sql_original": "SELECT * FORM customers",
  "corrected": true,
  "fix_description": "Fixed typo: 'FORM' should be 'FROM'",
  "correction_attempts": 1
}
```

### Validation Settings (`config/llm.yaml`)

```yaml
validation:
  max_retries: 3           # Max retry attempts when validation fails
  enable_static_checks: true  # Data field and SQL matching validation
  enable_llm_judge: true      # LLM-based summary validation
  judge_model: "gpt-3.5-turbo"  # Model for LLM judge
```

### Adding Database Metadata

Rich metadata improves analysis quality:

```yaml
# config/databases.yaml
databases:
  my_database:
    dsn: "sqlite:///databases/my_database.db"
    metadata:
      description: "Short description of database contents"

      # Company context (injected into analysis prompts)
      company_info:
        name: "Company Name"
        industry: "Industry sector"
        data_period: "Time range of data (e.g., 2023-2024)"
        currency: "USD, EUR, etc."
        region: "Geographic scope"
        business_context: |
          Detailed explanation of what this database tracks and why.
          Helps the AI understand business goals and terminology.

      # Table descriptions (injected into schema)
      tables:
        table1: "Purpose and contents of table1"
        table2: "Purpose and contents of table2"
```

**Why this matters:**
- AI uses industry-specific terminology (e.g., "churn" in subscription business)
- Better understanding of business goals (e.g., "maximize customer lifetime value")
- More relevant insights (e.g., considers regional differences)

## Advanced Features

### Standalone Visualization

Create charts from any JSON data source, not just analysis results:

```bash
# From previous analysis
uv run python -m src.cli visualize results.json

# From external data export
uv run python -m src.cli visualize sales.json --type line --x month --y revenue

# From API response saved to file
curl api.example.com/data > data.json
uv run python -m src.cli visualize data.json --type bar --x category --y count
```

**Use Cases:**
- Re-visualize past analyses with different styles
- Create charts from external tools (Excel exports, API responses)
- Batch chart generation for reports
- Custom data pipelines

### Selective Step Execution

Run only specific parts of the pipeline for debugging:

```bash
# Only run analysis, skip visualization
uv run python -m src.cli analyze "Question" --steps "analysis"

# Run everything except visualization
uv run python -m src.cli analyze "Question" --steps "permission_check,clarity_check,complexity_classification,analysis"

# Only check if question is answerable (clarity check only)
uv run python -m src.cli analyze "Question" --steps "clarity_check"
```

**Available Steps:**
- `permission_check` - Validate user access
- `clarity_check` - Can we answer this?
- `complexity_classification` - Simple vs complex?
- `analysis` - Execute SQL and generate summary
- `visualization` - Create charts

**Note:** Schema retrieval always runs (required by all agents).

### Tool Execution Logging

All tool executions are logged to `logs/runs/{run_id}.json`:

```json
{
  "run_id": "run_20250109_103045",
  "timestamp": "2025-01-09T10:30:45",
  "user_id": "alice",
  "database_id": "sales_demo",
  "question": "What are the top 5 products by revenue?",
  "tools": [
    {
      "name": "get_schema",
      "result": "Database: sales_demo\n..."
    },
    {
      "name": "execute_sql",
      "sql": "SELECT p.name, SUM(oi.quantity * oi.unit_price) as revenue...",
      "result": {
        "data": [...],
        "row_count": 5
      },
      "corrected": false,
      "execution_time_ms": 15
    }
  ]
}
```

**Use Cases:**
- Debugging agent behavior
- Validation and guardrails
- Performance monitoring
- Audit trail

## Troubleshooting

### "No module named 'smolagents'"

**Cause:** Dependencies not installed or virtual environment not activated.

**Solution:**
```bash
uv sync  # Re-sync dependencies
```

### "API key not found"

**Cause:** OpenRouter API key not set.

**Solution:**
```bash
export OPENROUTER_API_KEY="your-key-here"

# Or add to .env file:
echo "OPENROUTER_API_KEY=your-key-here" > .env
```

### "Permission denied" when accessing database

**Cause:** User doesn't have access to specified database.

**Solution:**
1. Check `config/users.yaml` - is database in user's list?
2. Edit config to add database to user's `databases` array
3. Restart CLI (config loaded on startup)

Example:
```yaml
user_permissions:
  alice:
    databases:
      - sales_demo
      - my_database  # Add this
```

### "No solution found when resolving dependencies"

**Cause:** Python version too old.

**Solution:**
```bash
# Check Python version (need 3.10+)
python --version

# Set Python version with uv
uv python pin 3.10

# Re-sync
uv sync
```

### Agent returns errors or incorrect JSON

**Possible Causes:**
1. API key invalid or expired
2. Wrong model (some don't support structured output)
3. Network issues

**Solutions:**
```bash
# 1. Verify API key
echo $OPENROUTER_API_KEY

# 2. Try a different model in config/llm.yaml
# model: "openrouter/openai/gpt-4o"  # Known to work well

# 3. Check network connectivity
curl https://openrouter.ai/api/v1/models

# 4. Look at agent debug output (printed to console)
uv run python -m src.cli analyze "Question" --database sales_demo
```

### Charts not generating

**Possible Causes:**
1. matplotlib not installed
2. `plots/` directory permissions
3. Visualization agent errors

**Solutions:**
```bash
# 1. Check matplotlib
uv run python -c "import matplotlib; print('OK')"

# 2. Ensure plots directory exists
mkdir -p plots

# 3. Try standalone visualization to isolate issue
uv run python -m src.cli visualize examples/sample_analysis_result.json
```

### SQL queries failing

**Possible Causes:**
1. Database file missing
2. Table/column names incorrect
3. SQL syntax errors

**Solutions:**
```bash
# 1. Check database file exists
ls databases/sales_demo.db

# 2. Recreate database if needed
uv run python scripts/create_demo_db.py

# 3. View schema to verify table names
uv run python -m src.cli schema sales_demo

# 4. Check SQL execution logs
ls logs/runs/
cat logs/runs/run_*.json  # Most recent
```

### Tests failing

**Cause:** Database or configuration issues.

**Solutions:**
```bash
# Recreate database
uv run python scripts/create_demo_db.py

# Clear cache
rm -rf .pytest_cache __pycache__

# Run tests with verbose output
uv run pytest tests/test_permissions.py -v -s

# Run specific test
uv run pytest tests/test_permissions.py::test_alice_can_access_sales_demo -v
```

## Development History

### Version 1.1 - Structured JSON Agents

**Refactored clarity and complexity agents** from full CodeAgent to lightweight structured JSON API calls:

**Before:**
```python
agent = ToolCallingAgent(tools=[], model=model)
result = agent.run(prompt)
# Parse JSON from string result
```

**After:**
```python
result = call_structured_llm(
    system_prompt=get_clarity_agent_prompt(schema),
    user_prompt=f"Question: {question}",
    model_class=ClarityResult,  # Pydantic model with JSON schema
    model="openai/gpt-4.1"
)
# Returns type-safe ClarityResult directly
```

**Benefits:**
- 🚀 Faster (no agent framework overhead)
- 💰 Cheaper (300 tokens max vs full agent)
- ✅ Type-safe (JSON schema enforcement at LLM level)
- 📊 100% Accuracy maintained on evaluation sets

### Version 1.0 - Initial Release

**Features:**
- 4 AI agents (clarity, complexity, analysis, visualization)
- CLI interface with 6 commands
- Permission system
- SQL error correction
- Visualization with company styling
- 27 infrastructure tests

---

For implementation details, see [ARCHITECTURE.md](ARCHITECTURE.md).

For limitations and future work, see [LIMITATIONS.md](LIMITATIONS.md).

For assignment requirements proof, see [DELIVERABLES.md](DELIVERABLES.md).
