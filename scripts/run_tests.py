#!/usr/bin/env python3
"""
Simple Test Runner

Runs three main test suites:
1. Agent Evaluation (clarity, complexity, 4 simple SQL examples)
2. SQL Generation & Permissions Tests (pytest)
3. Visualization Tests (pytest)
"""

import sys
import subprocess
import time
from pathlib import Path

# Add project root to path (parent of scripts/)
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def print_section(title: str):
    """Print a section header."""
    print("\n" + "=" * 80)
    print(f" {title}")
    print("=" * 80 + "\n")


def run_agent_evaluation():
    """Run agent evaluation (clarity, complexity, 4 simple SQL examples).

    Returns:
        tuple: (all_passed: bool, warnings: list, failures: list)
    """
    print_section("TEST 1: AGENT EVALUATION")

    from tests.evaluation.evaluate_clarity import evaluate_clarity_agent
    from tests.evaluation.evaluate_complexity import evaluate_complexity_agent
    from tests.evaluation.evaluate_sql_generation import SQLEvaluator

    start = time.time()
    warnings = []
    failures = []

    # Clarity agent
    print("▶ Running Clarity Agent Evaluation...")
    clarity_report = evaluate_clarity_agent(verbose=False)
    print(f"  Clarity: {clarity_report['passed']}/{clarity_report['total']} passed ({clarity_report['accuracy']:.1f}%)")

    # Collect clarity failures
    if clarity_report['accuracy'] < 100.0:
        failures.append({
            'suite': 'Clarity Agent',
            'message': f"Failed {clarity_report['total'] - clarity_report['passed']}/{clarity_report['total']} test cases"
        })

    # Complexity agent
    print("\n▶ Running Complexity Agent Evaluation...")
    complexity_report = evaluate_complexity_agent(verbose=False)
    print(f"  Complexity: {complexity_report['passed']}/{complexity_report['total']} passed ({complexity_report['accuracy']:.1f}%)")

    # Collect complexity failures
    if complexity_report['accuracy'] < 100.0:
        failures.append({
            'suite': 'Complexity Agent',
            'message': f"Failed {complexity_report['total'] - complexity_report['passed']}/{complexity_report['total']} test cases"
        })

    # 4 Simple SQL examples only over chinook
    print("\n▶ Running SQL Generation (4 simple examples) on chinook")
    sql_evaluator = SQLEvaluator(user_id="alice")
    sql_report = sql_evaluator.evaluate_all(
        databases=["chinook"],  # List of databases
        complexity="simple",  # Only simple queries
        verbose=False
    )

    # Limit to first 4 examples and collect warnings/failures
    for i, result in enumerate(sql_report.results[:4], 1):
        if result.success:
            if result.passed_flexible and not result.passed:
                # Warning: Passed flexible but not strict (column names differ)
                warnings.append({
                    'suite': 'SQL Generation',
                    'test': f"Test {i}: {result.question[:60]}...",
                    'message': 'Data matches but column names differ',
                    'details': result.column_name_diff
                })
            elif not result.passed_flexible:
                # Complete failure
                failures.append({
                    'suite': 'SQL Generation',
                    'test': f"Test {i}: {result.question[:60]}...",
                    'message': 'Data values do not match expected results',
                    'expected_rows': result.expected_row_count,
                    'actual_rows': result.actual_row_count
                })
        else:
            # Execution error
            failures.append({
                'suite': 'SQL Generation',
                'test': f"Test {i}: {result.question[:60]}...",
                'message': f'Execution failed: {result.error_message}'
            })

    passed_flexible = sum(1 for r in sql_report.results[:4] if r.passed_flexible)
    print(f"  SQL Generation: {passed_flexible}/4 passed (flexible matching)")

    elapsed = time.time() - start
    print(f"\n⏱  Agent evaluation completed in {elapsed:.1f}s")

    # Overall result
    all_passed = (
        clarity_report['accuracy'] == 100.0 and
        complexity_report['accuracy'] == 100.0 and
        passed_flexible >= 3  # Allow 1 failure in SQL
    )

    return all_passed, warnings, failures


def run_sql_permissions_tests():
    """Run SQL generation and permissions tests using pytest."""
    print_section("TEST 2: SQL GENERATION & PERMISSIONS (pytest)")

    try:
        # Run permissions and analysis tests
        result = subprocess.run(
            ["uv", "run", "pytest",
             "tests/test_permissions.py",
             "tests/test_analysis.py",
             "-v"],
            capture_output=False,
            text=True
        )
        return result.returncode == 0
    except Exception as e:
        print(f"✗ Error running pytest: {e}")
        return False


def run_visualization_tests():
    """Run visualization tests using pytest."""
    print_section("TEST 3: VISUALIZATION (pytest)")

    try:
        result = subprocess.run(
            ["uv", "run", "pytest",
             "tests/test_visualization.py",
             "-v"],
            capture_output=False,
            text=True
        )
        return result.returncode == 0
    except Exception as e:
        print(f"✗ Error running pytest: {e}")
        return False


def run_visualization_agent_test():
    """Run SQL generation and permissions tests using pytest."""
    print_section("TEST 3: Visualization agent (pytest)")

    try:
        # Run permissions and analysis tests
        result = subprocess.run(
            ["uv", "run", "pytest",
             "tests/test_visualization_agent.py",
             "-v"],
            capture_output=False,
            text=True
        )
        return result.returncode == 0
    except Exception as e:
        print(f"✗ Error running pytest: {e}")
        return False

def main():
    """Run all test suites."""
    print("\n" + "=" * 80)
    print(" DATA ANALYST - COMPREHENSIVE TEST SUITE")
    print("=" * 80)

    overall_start = time.time()
    results = {}
    all_warnings = []
    all_failures = []

    # Test 1: Agent Evaluation
    try:
        passed, warnings, failures = run_agent_evaluation()
        results['agent_eval'] = passed
        all_warnings.extend(warnings)
        all_failures.extend(failures)
    except Exception as e:
        print(f"\n✗ Agent evaluation failed with error: {e}")
        results['agent_eval'] = False
        all_failures.append({
            'suite': 'Agent Evaluation',
            'message': f'Exception: {str(e)}'
        })

    # Test 2: SQL & Permissions
    try:
        results['sql_permissions'] = run_sql_permissions_tests()
    except Exception as e:
        print(f"\n✗ SQL & Permissions tests failed with error: {e}")
        results['sql_permissions'] = False
        all_failures.append({
            'suite': 'SQL & Permissions',
            'message': f'Exception: {str(e)}'
        })

    # Test 3: Visualization
    try:
        results['visualization'] = run_visualization_tests()
    except Exception as e:
        print(f"\n✗ Visualization tests failed with error: {e}")
        results['visualization'] = False
        all_failures.append({
            'suite': 'Visualization',
            'message': f'Exception: {str(e)}'
        })

    # Test 4: Visualization Agent
    try:
        results['visualization_agent'] = run_visualization_agent_test()
    except Exception as e:
        print(f"\n✗ Visualization Agent tests failed with error: {e}")
        results['visualization_agent'] = False
        all_failures.append({
            'suite': 'Visualization Agent',
            'message': f'Exception: {str(e)}'
        })

    # Summary
    total_time = time.time() - overall_start

    print("\n" + "=" * 80)
    print(" TEST SUMMARY")
    print("=" * 80)

    print("\n┌─────────────────────────────────┬────────────┐")
    print("│ Test Suite                      │ Status     │")
    print("├─────────────────────────────────┼────────────┤")

    for name, passed in [
        ("Agent Evaluation", results.get('agent_eval', False)),
        ("SQL Generation & Permissions", results.get('sql_permissions', False)),
        ("Visualization", results.get('visualization', False)),
        ("Visualization Agent", results.get('visualization_agent', False))
    ]:
        status = "✓ PASS" if passed else "✗ FAIL"
        color = "\033[92m" if passed else "\033[91m"  # Green or Red
        reset = "\033[0m"
        print(f"│ {name:31} │ {color}{status:10}{reset} │")

    print("└─────────────────────────────────┴────────────┘")

    # Display warnings section
    if all_warnings:
        print("\n" + "=" * 80)
        print(" WARNINGS")
        print("=" * 80)
        print(f"\n⚠️  {len(all_warnings)} warning(s) found:\n")

        for i, warning in enumerate(all_warnings, 1):
            print(f"{i}. [{warning['suite']}]")
            if 'test' in warning:
                print(f"   Test: {warning['test']}")
            print(f"   Message: {warning['message']}")
            if 'details' in warning and warning['details']:
                print(f"   Details: {warning['details']}")
            print()

    # Display failures section
    if all_failures:
        print("\n" + "=" * 80)
        print(" FAILURES")
        print("=" * 80)
        print(f"\n✗ {len(all_failures)} failure(s) found:\n")

        for i, failure in enumerate(all_failures, 1):
            print(f"{i}. [{failure['suite']}]")
            if 'test' in failure:
                print(f"   Test: {failure['test']}")
            print(f"   Message: {failure['message']}")
            if 'expected_rows' in failure:
                print(f"   Expected rows: {failure['expected_rows']}, Actual rows: {failure['actual_rows']}")
            print()

    all_passed = all(results.values())

    print(f"\nTotal time: {total_time:.1f}s")

    if all_passed:
        if all_warnings:
            print(f"\n✅ ALL TESTS PASSED (with {len(all_warnings)} warning(s))")
        else:
            print("\n✅ ALL TESTS PASSED!")
        sys.exit(0)
    else:
        print(f"\n❌ SOME TESTS FAILED ({len(all_failures)} failure(s))")
        sys.exit(1)


if __name__ == "__main__":
    main()
