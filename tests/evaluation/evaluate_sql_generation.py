"""
SQL Generation Evaluation Framework

This module provides tools for evaluating the analysis agent's SQL generation
capabilities against a benchmark dataset.

Note that this is SQL generation. LLM might hallucinate from the SQL results to actual results in the dataset.

Current shortcomings:
- Row count strictness: LLM sql might return truncated results, while the original query doesn't. And this might be an issue.
- More nuanced partial credit: It currently doesn't provide partial credits if a fraction of rows match. This is only useful in certain specific scenario.
- Ordered vs unordered result semantics: We are currently not checking order by comparison. As we do a reordering to compare rows.
- Better SQL pattern checks: Ideally should do something along the lines of AST. Right now it is as string match!
"""

import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime

# Import project modules
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.orchestrator import run_request
from src.core.database import DatabaseRegistry
from src.core.models import AnalysisResult


@dataclass
class TestCase:
    """A single SQL generation test case."""
    id: str
    database: str
    question: str
    complexity: str
    complexity_reason: str
    expected_sql: str
    sql_patterns: List[str]
    expected_columns: List[str]
    tags: List[str]

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TestCase":
        """Create TestCase from dictionary."""
        return cls(**data)


@dataclass
class EvaluationResult:
    """Result of evaluating a single test case."""
    test_id: str
    question: str
    complexity: str
    database: str

    # Execution results
    success: bool
    error_message: Optional[str] = None

    # Agent output
    generated_sql: Optional[str] = None
    expected_sql: Optional[str] = None

    # Comparison results
    results_match: bool = False  # Strict: data + column names match
    data_values_match: bool = False  # Flexible: data matches (ignoring column names)
    sql_patterns_matched: List[str] = field(default_factory=list)
    sql_patterns_missing: List[str] = field(default_factory=list)
    columns_match: bool = False
    column_name_diff: Optional[Dict[str, Any]] = None  # Details about column name differences

    # Validation results
    validation_status: Optional[str] = None
    validation_passed: bool = False

    # Performance metrics
    execution_time_ms: float = 0.0
    retry_count: int = 0

    # Detailed comparison
    expected_row_count: int = 0
    actual_row_count: int = 0
    sample_difference: Optional[str] = None

    @property
    def passed(self) -> bool:
        """Overall pass/fail status (strict matching)."""
        return self.success and self.results_match

    @property
    def passed_flexible(self) -> bool:
        """Flexible pass status (data values match, ignoring column names)."""
        return self.success and self.data_values_match


@dataclass
class EvaluationReport:
    """Aggregate evaluation report."""
    timestamp: str
    total_cases: int
    passed_cases: int  # Strict: data + column names
    failed_cases: int

    # NEW: Flexible passing (data values match, ignoring column names)
    passed_cases_flexible: int = 0

    # By complexity (strict)
    simple_total: int = 0
    simple_passed: int = 0
    medium_total: int = 0
    medium_passed: int = 0
    hard_total: int = 0
    hard_passed: int = 0

    # NEW: By complexity (flexible)
    simple_passed_flexible: int = 0
    medium_passed_flexible: int = 0
    hard_passed_flexible: int = 0

    # By database
    by_database: Dict[str, Dict[str, int]] = field(default_factory=dict)

    # Performance
    avg_execution_time_ms: float = 0.0
    avg_retry_count: float = 0.0

    # Results
    results: List[EvaluationResult] = field(default_factory=list)

    @property
    def accuracy(self) -> float:
        """Overall accuracy percentage (strict)."""
        if self.total_cases == 0:
            return 0.0
        return (self.passed_cases / self.total_cases) * 100

    @property
    def accuracy_flexible(self) -> float:
        """Overall accuracy percentage (flexible - data values only)."""
        if self.total_cases == 0:
            return 0.0
        return (self.passed_cases_flexible / self.total_cases) * 100

    @property
    def simple_accuracy(self) -> float:
        """Simple questions accuracy (strict)."""
        if self.simple_total == 0:
            return 0.0
        return (self.simple_passed / self.simple_total) * 100

    @property
    def simple_accuracy_flexible(self) -> float:
        """Simple questions accuracy (flexible)."""
        if self.simple_total == 0:
            return 0.0
        return (self.simple_passed_flexible / self.simple_total) * 100

    @property
    def medium_accuracy(self) -> float:
        """Medium questions accuracy (strict)."""
        if self.medium_total == 0:
            return 0.0
        return (self.medium_passed / self.medium_total) * 100

    @property
    def medium_accuracy_flexible(self) -> float:
        """Medium questions accuracy (flexible)."""
        if self.medium_total == 0:
            return 0.0
        return (self.medium_passed_flexible / self.medium_total) * 100

    @property
    def hard_accuracy(self) -> float:
        """Hard questions accuracy (strict)."""
        if self.hard_total == 0:
            return 0.0
        return (self.hard_passed / self.hard_total) * 100

    @property
    def hard_accuracy_flexible(self) -> float:
        """Hard questions accuracy (flexible)."""
        if self.hard_total == 0:
            return 0.0
        return (self.hard_passed_flexible / self.hard_total) * 100


class SQLEvaluator:
    """Evaluator for SQL generation quality."""

    def __init__(self, user_id: str = "alice"):
        """Initialize evaluator.

        Args:
            user_id: User ID to use for database access (default: alice, has access to all DBs)
        """
        self.user_id = user_id
        self.db_registry = DatabaseRegistry()

    def load_test_cases(self, database: str, complexity: Optional[str] = None) -> List[TestCase]:
        """Load test cases from JSONL file.

        Args:
            database: Database name (chinook, northwind)
            complexity: Optional complexity filter (simple, medium, hard)

        Returns:
            List of test cases
        """
        dataset_path = Path(__file__).parent / "datasets" / f"{database}_questions.jsonl"

        if not dataset_path.exists():
            raise FileNotFoundError(f"Dataset not found: {dataset_path}")

        cases = []
        with open(dataset_path, 'r') as f:
            for line in f:
                data = json.loads(line)
                if complexity is None or data["complexity"] == complexity:
                    cases.append(TestCase.from_dict(data))

        return cases

    def load_all_test_cases(self) -> List[TestCase]:
        """Load all test cases from all databases."""
        all_cases = []
        for database in ["chinook", "northwind"]:
            try:
                cases = self.load_test_cases(database)
                all_cases.extend(cases)
            except FileNotFoundError:
                print(f"Warning: Dataset for {database} not found")
        return all_cases

    def execute_expected_sql(self, test_case: TestCase) -> Optional[List[Dict[str, Any]]]:
        """Execute the expected SQL and return results.

        Args:
            test_case: Test case with expected SQL

        Returns:
            Query results or None if error
        """
        try:
            engine = self.db_registry.get_engine(test_case.database)
            conn = engine.raw_connection()
            cursor = conn.cursor()
            cursor.execute(test_case.expected_sql)

            # Get column names
            columns = [desc[0] for desc in cursor.description]

            # Fetch results and convert to list of dicts
            rows = cursor.fetchall()
            results = []
            for row in rows:
                results.append(dict(zip(columns, row)))

            return results
        except Exception as e:
            print(f"Error executing expected SQL: {e}")
            return None

    def compare_results(
        self,
        expected_results: List[Dict[str, Any]],
        actual_results: List[Dict[str, Any]],
        test_case: TestCase
    ) -> Dict[str, Any]:
        """Compare expected and actual query results.

        Args:
            expected_results: Results from expected SQL
            actual_results: Results from agent SQL
            test_case: Test case being evaluated

        Returns:
            Comparison details dictionary
        """
        comparison = {
            "results_match": False,
            "data_values_match": False,  # NEW: Data match ignoring column names
            "columns_match": False,
            "expected_row_count": len(expected_results),
            "actual_row_count": len(actual_results),
            "sample_difference": None,
            "column_name_diff": None  # NEW: Details about column name differences
        }

        # Check row counts
        if len(expected_results) != len(actual_results):
            # @TODO: This should be handled better. Currently if the results have more than X rows. In Agent Analysis we decrease the count.
            comparison["sample_difference"] = (
                f"Row count mismatch: expected {len(expected_results)}, "
                f"got {len(actual_results)}"
            )
            return comparison

        # Check if both are empty
        if len(expected_results) == 0:
            comparison["results_match"] = True
            comparison["data_values_match"] = True
            comparison["columns_match"] = True
            return comparison

        # Check column names (order-independent)
        expected_cols = set(expected_results[0].keys())
        actual_cols = set(actual_results[0].keys())
        comparison["columns_match"] = expected_cols == actual_cols

        if not comparison["columns_match"]:
            # Store column name differences separately
            missing_cols = expected_cols - actual_cols
            extra_cols = actual_cols - expected_cols
            comparison["column_name_diff"] = {
                "expected": sorted(expected_cols),
                "actual": sorted(actual_cols),
                "missing": sorted(missing_cols) if missing_cols else [],
                "extra": sorted(extra_cols) if extra_cols else []
            }

        # Compare data values ignoring column names
        # Map by position instead of column name
        if len(expected_cols) == len(actual_cols):
            try:
                # Create position-based comparison
                # Convert each row to a set of values (order-independent)
                def row_to_values_only(row):
                    """Convert row to frozenset of values only (ignore keys)."""
                    values = []
                    for value in row.values():
                        if isinstance(value, float):
                            # Round floats for comparison
                            values.append(('float', round(value, 2)))
                        elif isinstance(value, int):
                            values.append(('int', value))
                        elif value is None:
                            values.append(('none', None))
                        else:
                            # String values
                            values.append(('str', str(value)))
                    # Sort values by type then value to make comparison order-independent
                    return tuple(sorted(values))

                expected_value_sets = set(row_to_values_only(row) for row in expected_results)
                actual_value_sets = set(row_to_values_only(row) for row in actual_results)

                comparison["data_values_match"] = expected_value_sets == actual_value_sets

                if not comparison["data_values_match"] and len(expected_value_sets) > 0:
                    # Debug: check what's different
                    missing_rows = expected_value_sets - actual_value_sets
                    extra_rows = actual_value_sets - expected_value_sets
                    if missing_rows or extra_rows:
                        comparison["sample_difference"] = (
                            comparison.get("sample_difference", "") +
                            f" [Value comparison: {len(missing_rows)} missing, {len(extra_rows)} extra]"
                        )

            except Exception as e:
                # If value comparison fails, fall back to not matching
                comparison["data_values_match"] = False
                if not comparison.get("sample_difference"):
                    comparison["sample_difference"] = f"Value comparison error: {str(e)}"

        # Compare data with column names (original strict comparison)
        if comparison["columns_match"]:
            def row_to_comparable(row):
                """Convert row to comparable format."""
                # Handle floats with rounding
                normalized = {}
                for key, value in row.items():
                    if isinstance(value, float):
                        normalized[key] = round(value, 2)
                    else:
                        normalized[key] = value
                return frozenset(normalized.items())

            expected_set = set(row_to_comparable(row) for row in expected_results)
            actual_set = set(row_to_comparable(row) for row in actual_results)

            if expected_set == actual_set:
                comparison["results_match"] = True
            else:
                # Find differences
                missing = expected_set - actual_set
                extra = actual_set - expected_set

                if missing or extra:
                    diff_parts = []
                    if missing:
                        diff_parts.append(f"Missing rows: {len(missing)}")
                    if extra:
                        diff_parts.append(f"Extra rows: {len(extra)}")
                    comparison["sample_difference"] = ", ".join(diff_parts)
        else:
            # Can't do strict comparison if columns don't match
            if comparison["data_values_match"]:
                comparison["sample_difference"] = (
                    f"Column names differ but data values match. "
                    f"Expected columns: {sorted(expected_cols)}, "
                    f"Got: {sorted(actual_cols)}"
                )
            else:
                comparison["sample_difference"] = (
                    f"Column mismatch: expected {expected_cols}, got {actual_cols}"
                )

        return comparison

    def check_sql_patterns(self, sql: str, expected_patterns: List[str]) -> tuple[List[str], List[str]]:
        """Check if SQL contains expected patterns.

        Args:
            sql: Generated SQL query
            expected_patterns: List of expected patterns (e.g., "JOIN", "GROUP BY")

        Returns:
            Tuple of (matched_patterns, missing_patterns)
        """
        sql_upper = sql.upper()
        matched = []
        missing = []

        for pattern in expected_patterns:
            if pattern.upper() in sql_upper:
                matched.append(pattern)
            else:
                missing.append(pattern)

        return matched, missing

    def evaluate_test_case(self, test_case: TestCase) -> EvaluationResult:
        """Evaluate a single test case.

        Args:
            test_case: Test case to evaluate

        Returns:
            Evaluation result
        """
        result = EvaluationResult(
            test_id=test_case.id,
            question=test_case.question,
            complexity=test_case.complexity,
            database=test_case.database,
            success=False,
            expected_sql=test_case.expected_sql
        )

        # Run the agent
        start_time = time.time()
        try:
            analysis, _, error_msg = run_request(
                user_id=self.user_id,
                db_id=test_case.database,
                question=test_case.question,
                steps=["analysis"]
            )

            result.execution_time_ms = (time.time() - start_time) * 1000

            # Check if there was an error
            if error_msg:
                result.success = False
                result.error_message = error_msg
                return result

            if analysis is None:
                result.success = False
                result.error_message = "Analysis returned None"
                return result

            result.success = True

            # Extract generated SQL
            if analysis.sql_queries and len(analysis.sql_queries) > 0:
                result.generated_sql = analysis.sql_queries[-1]  # Use the final SQL
            else:
                result.error_message = "No SQL generated by agent"
                return result

            # Check validation status
            result.validation_status = analysis.validation_status
            result.validation_passed = analysis.validation_status == "valid"

            # Execute expected SQL
            expected_results = self.execute_expected_sql(test_case)
            if expected_results is None:
                result.error_message = "Failed to execute expected SQL"
                return result

            # Get actual results from analysis
            actual_results = analysis.data if analysis.data else []

            # Compare results
            comparison = self.compare_results(expected_results, actual_results, test_case)
            result.results_match = comparison["results_match"]
            result.data_values_match = comparison["data_values_match"]  # NEW
            result.columns_match = comparison["columns_match"]
            result.column_name_diff = comparison["column_name_diff"]  # NEW
            result.expected_row_count = comparison["expected_row_count"]
            result.actual_row_count = comparison["actual_row_count"]
            result.sample_difference = comparison["sample_difference"]

            # Check SQL patterns
            matched, missing = self.check_sql_patterns(result.generated_sql, test_case.sql_patterns)
            result.sql_patterns_matched = matched
            result.sql_patterns_missing = missing

        except Exception as e:
            result.success = False
            result.error_message = str(e)
            result.execution_time_ms = (time.time() - start_time) * 1000

        return result

    def evaluate_all(
        self,
        databases: Optional[List[str]] = None,
        complexity: Optional[str] = None,
        verbose: bool = True
    ) -> EvaluationReport:
        """Evaluate all test cases.

        Args:
            databases: Optional list of databases to evaluate (default: all)
            complexity: Optional complexity filter
            verbose: Print progress updates

        Returns:
            Evaluation report
        """
        # Load test cases
        all_cases = []
        if databases is None:
            databases = ["chinook", "northwind"]

        for database in databases:
            try:
                cases = self.load_test_cases(database, complexity)
                all_cases.extend(cases)
            except FileNotFoundError:
                if verbose:
                    print(f"Warning: Dataset for {database} not found")

        if not all_cases:
            raise ValueError("No test cases found")

        # Initialize report
        report = EvaluationReport(
            timestamp=datetime.now().isoformat(),
            total_cases=len(all_cases),
            passed_cases=0,
            failed_cases=0
        )

        # Evaluate each case
        for i, test_case in enumerate(all_cases, 1):
            if verbose:
                print(f"\n[{i}/{len(all_cases)}] Evaluating: {test_case.id}")
                print(f"  Question: {test_case.question[:60]}...")

            eval_result = self.evaluate_test_case(test_case)
            report.results.append(eval_result)

            # Update counts (strict)
            if eval_result.passed:
                report.passed_cases += 1
                if verbose:
                    print(f"  ✓ PASSED (strict)")
            else:
                report.failed_cases += 1
                # Check if flexible pass
                if eval_result.passed_flexible:
                    if verbose:
                        print(f"  ⚠ PASSED (flexible - data matches, column names differ)")
                else:
                    if verbose:
                        print(f"  ✗ FAILED: {eval_result.error_message or eval_result.sample_difference}")

            # Update flexible counts
            if eval_result.passed_flexible:
                report.passed_cases_flexible += 1

            # Update complexity counts (strict)
            if test_case.complexity == "simple":
                report.simple_total += 1
                if eval_result.passed:
                    report.simple_passed += 1
                if eval_result.passed_flexible:
                    report.simple_passed_flexible += 1
            elif test_case.complexity == "medium":
                report.medium_total += 1
                if eval_result.passed:
                    report.medium_passed += 1
                if eval_result.passed_flexible:
                    report.medium_passed_flexible += 1
            elif test_case.complexity == "hard":
                report.hard_total += 1
                if eval_result.passed:
                    report.hard_passed += 1
                if eval_result.passed_flexible:
                    report.hard_passed_flexible += 1

            # Update database counts
            if test_case.database not in report.by_database:
                report.by_database[test_case.database] = {
                    "total": 0,
                    "passed": 0,
                    "passed_flexible": 0
                }
            report.by_database[test_case.database]["total"] += 1
            if eval_result.passed:
                report.by_database[test_case.database]["passed"] += 1
            if eval_result.passed_flexible:
                report.by_database[test_case.database]["passed_flexible"] += 1

        # Calculate averages
        if report.results:
            report.avg_execution_time_ms = sum(r.execution_time_ms for r in report.results) / len(report.results)
            report.avg_retry_count = sum(r.retry_count for r in report.results) / len(report.results)

        return report

    def print_report(self, report: EvaluationReport):
        """Print evaluation report to console.

        Args:
            report: Evaluation report to print
        """
        print("\n" + "=" * 70)
        print(" SQL GENERATION EVALUATION REPORT")
        print("=" * 70)
        print(f"Timestamp: {report.timestamp}")
        print(f"Total Questions: {report.total_cases}")
        print(f"\nOverall Accuracy (Strict - exact column names): {report.accuracy:.1f}% ({report.passed_cases}/{report.total_cases})")
        print(f"Overall Accuracy (Flexible - data values only): {report.accuracy_flexible:.1f}% ({report.passed_cases_flexible}/{report.total_cases})")

        print("\n" + "-" * 70)
        print("BY COMPLEXITY:")
        print("-" * 70)
        if report.simple_total > 0:
            print(f"  Simple:")
            print(f"    Strict:    {report.simple_accuracy:5.1f}% ({report.simple_passed}/{report.simple_total})")
            print(f"    Flexible:  {report.simple_accuracy_flexible:5.1f}% ({report.simple_passed_flexible}/{report.simple_total})")
        if report.medium_total > 0:
            print(f"  Medium:")
            print(f"    Strict:    {report.medium_accuracy:5.1f}% ({report.medium_passed}/{report.medium_total})")
            print(f"    Flexible:  {report.medium_accuracy_flexible:5.1f}% ({report.medium_passed_flexible}/{report.medium_total})")
        if report.hard_total > 0:
            print(f"  Hard:")
            print(f"    Strict:    {report.hard_accuracy:5.1f}% ({report.hard_passed}/{report.hard_total})")
            print(f"    Flexible:  {report.hard_accuracy_flexible:5.1f}% ({report.hard_passed_flexible}/{report.hard_total})")

        print("\n" + "-" * 70)
        print("BY DATABASE:")
        print("-" * 70)
        for db_name, stats in sorted(report.by_database.items()):
            accuracy_strict = (stats["passed"] / stats["total"]) * 100 if stats["total"] > 0 else 0
            accuracy_flex = (stats["passed_flexible"] / stats["total"]) * 100 if stats["total"] > 0 else 0
            print(f"  {db_name}:")
            print(f"    Strict:    {accuracy_strict:5.1f}% ({stats['passed']}/{stats['total']})")
            print(f"    Flexible:  {accuracy_flex:5.1f}% ({stats['passed_flexible']}/{stats['total']})")

        print("\n" + "-" * 70)
        print("PERFORMANCE:")
        print("-" * 70)
        print(f"  Avg Execution Time: {report.avg_execution_time_ms:.0f}ms")
        print(f"  Avg Retry Count: {report.avg_retry_count:.2f}")

        # Print failures
        failures = [r for r in report.results if not r.passed]
        if failures:
            print("\n" + "-" * 70)
            print(f"FAILED CASES ({len(failures)}):")
            print("-" * 70)
            for fail in failures:
                print(f"\n  {fail.test_id} ({fail.complexity})")
                print(f"  Question: {fail.question[:60]}...")
                reason = fail.error_message or fail.sample_difference or "Unknown error"
                print(f"  Reason: {reason}")

        print("\n" + "=" * 70)

    def save_report(self, report: EvaluationReport, filename: Optional[str] = None):
        """Save evaluation report to JSON file.

        Args:
            report: Evaluation report to save
            filename: Optional filename (default: timestamp-based)
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"evaluation_report_{timestamp}.json"

        reports_dir = Path(__file__).parent / "reports"
        reports_dir.mkdir(exist_ok=True)

        filepath = reports_dir / filename

        # Convert to dict
        report_dict = {
            "timestamp": report.timestamp,
            "summary": {
                "total_cases": report.total_cases,
                "passed_cases_strict": report.passed_cases,
                "passed_cases_flexible": report.passed_cases_flexible,
                "failed_cases": report.failed_cases,
                "accuracy_strict": report.accuracy,
                "accuracy_flexible": report.accuracy_flexible
            },
            "by_complexity": {
                "simple": {
                    "total": report.simple_total,
                    "passed_strict": report.simple_passed,
                    "passed_flexible": report.simple_passed_flexible,
                    "accuracy_strict": report.simple_accuracy,
                    "accuracy_flexible": report.simple_accuracy_flexible
                },
                "medium": {
                    "total": report.medium_total,
                    "passed_strict": report.medium_passed,
                    "passed_flexible": report.medium_passed_flexible,
                    "accuracy_strict": report.medium_accuracy,
                    "accuracy_flexible": report.medium_accuracy_flexible
                },
                "hard": {
                    "total": report.hard_total,
                    "passed_strict": report.hard_passed,
                    "passed_flexible": report.hard_passed_flexible,
                    "accuracy_strict": report.hard_accuracy,
                    "accuracy_flexible": report.hard_accuracy_flexible
                }
            },
            "by_database": {
                db: {
                    "total": stats["total"],
                    "passed_strict": stats["passed"],
                    "passed_flexible": stats["passed_flexible"],
                    "accuracy_strict": (stats["passed"] / stats["total"]) * 100 if stats["total"] > 0 else 0,
                    "accuracy_flexible": (stats["passed_flexible"] / stats["total"]) * 100 if stats["total"] > 0 else 0
                }
                for db, stats in report.by_database.items()
            },
            "performance": {
                "avg_execution_time_ms": report.avg_execution_time_ms,
                "avg_retry_count": report.avg_retry_count
            },
            "results": [
                {
                    "test_id": r.test_id,
                    "question": r.question,
                    "complexity": r.complexity,
                    "database": r.database,
                    "passed_strict": r.passed,
                    "passed_flexible": r.passed_flexible,
                    "success": r.success,
                    "results_match": r.results_match,
                    "data_values_match": r.data_values_match,
                    "columns_match": r.columns_match,
                    "column_name_diff": r.column_name_diff,
                    "validation_passed": r.validation_passed,
                    "error_message": r.error_message,
                    "sample_difference": r.sample_difference,
                    "execution_time_ms": r.execution_time_ms,
                    "generated_sql": r.generated_sql,
                    "expected_sql": r.expected_sql
                }
                for r in report.results
            ]
        }

        with open(filepath, 'w') as f:
            json.dump(report_dict, f, indent=2)

        print(f"\nReport saved to: {filepath}")


def main():
    """Main evaluation script."""
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate SQL generation quality")
    parser.add_argument(
        "--database",
        choices=["chinook", "northwind", "all"],
        default="all",
        help="Database to evaluate"
    )
    parser.add_argument(
        "--complexity",
        choices=["simple", "medium", "hard"],
        help="Filter by complexity level"
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help="Save report to JSON file"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress progress output"
    )

    args = parser.parse_args()

    # Determine databases
    databases = None if args.database == "all" else [args.database]

    # Run evaluation
    evaluator = SQLEvaluator(user_id="alice")
    report = evaluator.evaluate_all(
        databases=databases,
        complexity=args.complexity,
        verbose=not args.quiet
    )

    # Print report
    evaluator.print_report(report)

    # Save if requested
    if args.save:
        evaluator.save_report(report)


if __name__ == "__main__":
    main()
