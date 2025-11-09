"""
Full Evaluation Suite

Unified script to run all evaluations:
1. Clarity Agent
2. Complexity Agent
3. SQL Generation

Provides a comprehensive summary report of all agent performance.
"""

import sys
import time
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass
from typing import Optional

# Add project to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Import evaluators
from tests.evaluation.evaluate_clarity import evaluate_clarity_agent
from tests.evaluation.evaluate_complexity import evaluate_complexity_agent
from tests.evaluation.evaluate_sql_generation import SQLEvaluator


@dataclass
class FullEvaluationReport:
    """Complete evaluation report across all agents."""
    timestamp: str

    # Clarity results
    clarity_total: int
    clarity_passed: int
    clarity_accuracy: float
    clarity_time_seconds: float

    # Complexity results
    complexity_total: int
    complexity_passed: int
    complexity_accuracy: float
    complexity_time_seconds: float

    # SQL generation results
    sql_total: int
    sql_passed_strict: int
    sql_passed_flexible: int
    sql_accuracy_strict: float
    sql_accuracy_flexible: float
    sql_time_seconds: float

    # Overall
    total_time_seconds: float


def run_full_evaluation(
    sql_databases: Optional[list[str]] = None,
    sql_complexity: Optional[str] = None,
    verbose: bool = True
) -> FullEvaluationReport:
    """Run all evaluations and return comprehensive report.

    Args:
        sql_databases: Which databases to test for SQL evaluation (default: all)
        sql_complexity: Which complexity level for SQL (default: all)
        verbose: Show detailed output

    Returns:
        Full evaluation report
    """
    overall_start = time.time()

    if verbose:
        print("\n" + "=" * 80)
        print(" FULL EVALUATION SUITE")
        print("=" * 80)
        print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)

    # 1. Clarity Agent Evaluation
    if verbose:
        print("\n" + "▶" * 40)
        print(" 1. CLARITY AGENT EVALUATION")
        print("▶" * 40 + "\n")

    clarity_start = time.time()
    clarity_report = evaluate_clarity_agent(verbose=verbose)
    clarity_time = time.time() - clarity_start

    if verbose:
        print(f"\n⏱  Clarity evaluation completed in {clarity_time:.1f} seconds")

    # 2. Complexity Agent Evaluation
    if verbose:
        print("\n" + "▶" * 40)
        print(" 2. COMPLEXITY AGENT EVALUATION")
        print("▶" * 40 + "\n")

    complexity_start = time.time()
    complexity_report = evaluate_complexity_agent(verbose=verbose)
    complexity_time = time.time() - complexity_start

    if verbose:
        print(f"Complexity evaluation completed in {complexity_time:.1f} seconds")

    # 3. SQL Generation Evaluation
    if verbose:
        print("\n" + "▶" * 40)
        print(" 3. SQL GENERATION EVALUATION")
        print("▶" * 40 + "\n")

    sql_start = time.time()
    sql_evaluator = SQLEvaluator(user_id="alice")
    sql_report = sql_evaluator.evaluate_all(
        databases=sql_databases,
        complexity=sql_complexity,
        verbose=verbose
    )
    sql_time = time.time() - sql_start

    if verbose:
        print(f"\n⏱  SQL evaluation completed in {sql_time:.1f} seconds")
        # Print SQL report
        sql_evaluator.print_report(sql_report)

    total_time = time.time() - overall_start

    # Create comprehensive report
    full_report = FullEvaluationReport(
        timestamp=datetime.now().isoformat(),

        # Clarity
        clarity_total=clarity_report["total"],
        clarity_passed=clarity_report["passed"],
        clarity_accuracy=clarity_report["accuracy"],
        clarity_time_seconds=clarity_time,

        # Complexity
        complexity_total=complexity_report["total"],
        complexity_passed=complexity_report["passed"],
        complexity_accuracy=complexity_report["accuracy"],
        complexity_time_seconds=complexity_time,

        # SQL
        sql_total=sql_report.total_cases,
        sql_passed_strict=sql_report.passed_cases,
        sql_passed_flexible=sql_report.passed_cases_flexible,
        sql_accuracy_strict=sql_report.accuracy,
        sql_accuracy_flexible=sql_report.accuracy_flexible,
        sql_time_seconds=sql_time,

        # Overall
        total_time_seconds=total_time
    )

    return full_report


def print_summary_report(report: FullEvaluationReport):
    """Print comprehensive summary of all evaluations.

    Args:
        report: Full evaluation report
    """
    print("\n" + "=" * 80)
    print(" EVALUATION SUMMARY")
    print("=" * 80)
    print(f"Timestamp: {report.timestamp}")
    print(f"Total Time: {report.total_time_seconds:.1f} seconds")
    print("=" * 80)

    # Summary table
    print("\n┌─────────────────────┬────────┬─────────┬──────────┬──────────────┐")
    print("│ Agent               │ Total  │ Passed  │ Accuracy │ Time (sec)   │")
    print("├─────────────────────┼────────┼─────────┼──────────┼──────────────┤")

    # Clarity
    clarity_status = "✓" if report.clarity_accuracy == 100.0 else "✗"
    print(f"│ {clarity_status} Clarity          │  {report.clarity_total:4d}  │  {report.clarity_passed:4d}   │ {report.clarity_accuracy:6.1f}%  │    {report.clarity_time_seconds:8.1f}  │")

    # Complexity
    complexity_status = "✓" if report.complexity_accuracy == 100.0 else "✗"
    print(f"│ {complexity_status} Complexity       │  {report.complexity_total:4d}  │  {report.complexity_passed:4d}   │ {report.complexity_accuracy:6.1f}%  │    {report.complexity_time_seconds:8.1f}  │")

    # SQL Generation (Flexible)
    sql_status = "✓" if report.sql_accuracy_flexible >= 80.0 else "✗"
    print(f"│ {sql_status} SQL (Flexible)    │  {report.sql_total:4d}  │  {report.sql_passed_flexible:4d}   │ {report.sql_accuracy_flexible:6.1f}%  │    {report.sql_time_seconds:8.1f}  │")

    # SQL Generation (Strict)
    sql_strict_status = "✓" if report.sql_accuracy_strict >= 80.0 else "✗"
    print(f"│ {sql_strict_status} SQL (Strict)     │  {report.sql_total:4d}  │  {report.sql_passed_strict:4d}   │ {report.sql_accuracy_strict:6.1f}%  │    {report.sql_time_seconds:8.1f}  │")

    print("└─────────────────────┴────────┴─────────┴──────────┴──────────────┘")

    # Overall assessment
    print("\n" + "-" * 80)
    print(" OVERALL ASSESSMENT")
    print("-" * 80)

    all_perfect = (
        report.clarity_accuracy == 100.0 and
        report.complexity_accuracy == 100.0 and
        report.sql_accuracy_flexible >= 80.0
    )

    if all_perfect:
        print("✅ EXCELLENT - All agents performing well!")
        print(f"   • Clarity: Perfect classification (100%)")
        print(f"   • Complexity: Perfect classification (100%)")
        print(f"   • SQL Generation: {report.sql_accuracy_flexible:.1f}% accuracy (flexible)")
    else:
        print("⚠️  REVIEW NEEDED - Some agents need attention:")
        if report.clarity_accuracy < 100.0:
            print(f"   • Clarity: {report.clarity_accuracy:.1f}% (target: 100%)")
        if report.complexity_accuracy < 100.0:
            print(f"   • Complexity: {report.complexity_accuracy:.1f}% (target: 100%)")
        if report.sql_accuracy_flexible < 80.0:
            print(f"   • SQL Generation: {report.sql_accuracy_flexible:.1f}% (target: ≥80%)")

    print("\n" + "-" * 80)
    print(" PERFORMANCE BREAKDOWN")
    print("-" * 80)

    total_tests = report.clarity_total + report.complexity_total + report.sql_total
    avg_time_per_test = report.total_time_seconds / total_tests if total_tests > 0 else 0

    print(f"Total tests run: {total_tests}")
    print(f"Average time per test: {avg_time_per_test:.1f} seconds")
    print()
    print(f"Fastest: Clarity ({report.clarity_time_seconds / report.clarity_total:.1f}s per test)")
    print(f"Slowest: SQL Generation ({report.sql_time_seconds / report.sql_total:.1f}s per test)")

    print("\n" + "=" * 80)


def save_summary_json(report: FullEvaluationReport, filename: Optional[str] = None):
    """Save summary report to JSON file.

    Args:
        report: Full evaluation report
        filename: Optional filename (default: timestamp-based)
    """
    import json

    if filename is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"full_evaluation_{timestamp}.json"

    reports_dir = Path(__file__).parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    filepath = reports_dir / filename

    report_dict = {
        "timestamp": report.timestamp,
        "total_time_seconds": report.total_time_seconds,
        "clarity": {
            "total": report.clarity_total,
            "passed": report.clarity_passed,
            "accuracy": report.clarity_accuracy,
            "time_seconds": report.clarity_time_seconds
        },
        "complexity": {
            "total": report.complexity_total,
            "passed": report.complexity_passed,
            "accuracy": report.complexity_accuracy,
            "time_seconds": report.complexity_time_seconds
        },
        "sql_generation": {
            "total": report.sql_total,
            "passed_strict": report.sql_passed_strict,
            "passed_flexible": report.sql_passed_flexible,
            "accuracy_strict": report.sql_accuracy_strict,
            "accuracy_flexible": report.sql_accuracy_flexible,
            "time_seconds": report.sql_time_seconds
        }
    }

    with open(filepath, 'w') as f:
        json.dump(report_dict, f, indent=2)

    print(f"\n📊 Summary report saved to: {filepath}")


def main():
    """Run full evaluation suite."""
    import argparse

    parser = argparse.ArgumentParser(description="Run full evaluation suite")
    parser.add_argument(
        "--sql-database",
        choices=["chinook", "northwind", "all"],
        default="all",
        help="Which database(s) to test for SQL evaluation"
    )
    parser.add_argument(
        "--sql-complexity",
        choices=["simple", "medium", "hard"],
        help="Which complexity level for SQL evaluation (default: all)"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress detailed output, show only summary"
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help="Save summary report to JSON file"
    )

    args = parser.parse_args()

    # Determine SQL databases
    sql_databases = None if args.sql_database == "all" else [args.sql_database]

    # Run full evaluation
    report = run_full_evaluation(
        sql_databases=sql_databases,
        sql_complexity=args.sql_complexity,
        verbose=not args.quiet
    )

    # Print summary
    print_summary_report(report)

    # Save if requested
    if args.save:
        save_summary_json(report)

    # Exit with appropriate code
    all_passing = (
        report.clarity_accuracy == 100.0 and
        report.complexity_accuracy == 100.0 and
        report.sql_accuracy_flexible >= 80.0
    )

    sys.exit(0 if all_passing else 1)


if __name__ == "__main__":
    main()
