# SQL Generation Evaluation Datasets

This directory contains benchmark datasets for evaluating the analysis agent's SQL generation capabilities.

## Overview

- **Total Questions**: 20 (10 per database)
- **Databases**: Chinook (music store), Northwind (import/export)
- **Complexity Levels**: Simple (8), Medium (8), Hard (4)

## Dataset Format

Each line in the JSONL files contains one test case with the following structure:

```json
{
  "id": "unique_identifier",
  "database": "database_name",
  "question": "Natural language question",
  "complexity": "simple|medium|hard",
  "complexity_reason": "Explanation of complexity classification",
  "expected_sql": "Reference SQL query",
  "sql_patterns": ["list", "of", "expected", "patterns"],
  "expected_columns": ["list", "of", "column", "names"],
  "tags": ["categorization", "tags"]
}
```

## Complexity Criteria

### Simple (Column/table names somewhat apparent)
- **Characteristics**:
  - Question terms partially map to schema (e.g., "revenue" → invoices.Total)
  - Requires 2-3 table joins
  - Standard aggregations (SUM, COUNT, AVG)
  - Straightforward business logic
- **Challenge Level**: Still requires proper join conditions, aggregation logic, sorting
- **Example**: "What are the top 5 genres by total sales revenue?"

### Medium (Hidden schema mapping)
- **Characteristics**:
  - Tables/columns not explicitly mentioned in question
  - Requires domain knowledge (e.g., "support representative" → employees.SupportRepId)
  - May need subqueries, CASE statements, HAVING clauses
  - Implicit calculations (percentages, averages)
- **Challenge Level**: Moderate inference required, comparative analysis
- **Example**: "Which products are running critically low on inventory?"

### Hard (Multi-step reasoning + domain inference)
- **Characteristics**:
  - Requires intermediate calculations or multiple CTEs
  - Domain concepts not directly in schema (e.g., "customer loyalty" → RFM analysis)
  - Temporal comparisons and trend analysis
  - Complex business logic with thresholds
- **Challenge Level**: High-level business intelligence requiring decomposition
- **Example**: "Segment customers into loyalty tiers based on order frequency and spending"

## Database Domains

### Chinook (chinook.db)
**Domain**: Digital music store (tracks, albums, artists, customers, invoices)

**Key Tables**:
- `artists`, `albums`, `tracks`, `genres`, `media_types`
- `customers`, `invoices`, `invoice_items`
- `employees` (with self-referencing hierarchy)
- `playlists`, `playlist_track`

**Question Types**:
- Revenue analysis by genre/artist/media type
- Customer purchasing patterns and segmentation
- Employee hierarchy and performance
- Geographic sales analysis
- Track and album analysis

### Northwind (northwind_small.sqlite)
**Domain**: Import/export wholesale business (products, orders, suppliers)

**Key Tables**:
- `Product`, `Category`, `Supplier`
- `Customer`, `Order`, `OrderDetail`
- `Employee`, `Territory`, `Region`, `EmployeeTerritory`
- `Shipper`

**Question Types**:
- Inventory management and stock analysis
- Sales and revenue analysis
- Discount impact analysis
- Shipping performance metrics
- Employee and territory analysis
- Customer loyalty and segmentation

## Usage

### Loading Datasets

```python
import json
from pathlib import Path

def load_test_cases(database, complexity=None):
    """Load test cases from JSONL file."""
    path = Path(__file__).parent / "datasets" / f"{database}_questions.jsonl"
    cases = []
    with open(path) as f:
        for line in f:
            case = json.loads(line)
            if complexity is None or case["complexity"] == complexity:
                cases.append(case)
    return cases

# Load all chinook questions
all_chinook = load_test_cases("chinook")

# Load only simple northwind questions
simple_northwind = load_test_cases("northwind", "simple")
```

### Running Evaluations

```bash
# Run all evaluations
pytest tests/evaluation/test_sql_generation.py -v

# Run specific complexity level
pytest tests/evaluation/ -k "simple"
pytest tests/evaluation/ -k "medium"
pytest tests/evaluation/ -k "hard"

# Run specific database
pytest tests/evaluation/ -k "chinook"
pytest tests/evaluation/ -k "northwind"

# Generate full evaluation report
python tests/evaluation/evaluator.py --report
```

## Evaluation Metrics

The evaluation framework measures:

1. **Result Equivalence**: Do agent results match expected results?
2. **SQL Pattern Coverage**: Does generated SQL contain expected patterns?
3. **Column Accuracy**: Are the correct columns selected?
4. **Execution Success**: Does the SQL execute without errors?
5. **Validation Pass Rate**: Does it pass data validation and LLM-as-judge?

## Extending the Dataset

To add new test cases:

1. Follow the JSONL format above
2. Classify complexity appropriately:
   - Simple: Direct schema mapping, 2-3 joins
   - Medium: Implicit schema mapping, subqueries
   - Hard: Multi-step reasoning, CTEs, complex business logic
3. Ensure SQL is tested and returns expected results
4. Add relevant tags for categorization
5. Append to the appropriate database JSONL file

## Question Distribution

### Chinook Database (10 questions)
| Complexity | Count | IDs |
|------------|-------|-----|
| Simple | 4 | chinook_simple_001 to 004 |
| Medium | 4 | chinook_medium_001 to 004 |
| Hard | 2 | chinook_hard_001 to 002 |

**Topics Covered**:
- Revenue analysis (genres, media types)
- Customer geography and spending patterns
- Employee hierarchy and support performance
- Multi-table joins and aggregations
- Comparative analysis (Rock vs Jazz)
- Customer segmentation (RFM-style)

### Northwind Database (10 questions)
| Complexity | Count | IDs |
|------------|-------|-----|
| Simple | 4 | northwind_simple_001 to 004 |
| Medium | 4 | northwind_medium_001 to 004 |
| Hard | 2 | northwind_hard_001 to 002 |

**Topics Covered**:
- Product and inventory management
- Order and revenue analysis
- Employee performance metrics
- Shipping delay analysis
- Discount analysis
- Customer loyalty segmentation
- Product lifecycle trends

## Notes

- All SQL queries are designed for SQLite syntax
- Expected SQLs are reference implementations - semantically equivalent queries should also pass
- Some questions may have multiple valid SQL approaches
- The evaluation framework uses result comparison as the primary correctness metric

## Version History

- **v1.0** (2025-11-08): Initial dataset with 20 questions (10 chinook, 10 northwind)
