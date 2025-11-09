"""
Complexity Agent Evaluation

Simple evaluation script to test if the complexity agent correctly identifies
simple vs complex questions.
"""

import json
import sys
from pathlib import Path
from dataclasses import dataclass

# Add project to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.database import get_schema, DatabaseRegistry
from src.agents.complexity_agent import classify_complexity


@dataclass
class ComplexityTestCase:
    """Single test case for complexity evaluation."""
    id: str
    database: str
    question: str
    expected_is_complex: bool
    reason: str

    @classmethod
    def from_dict(cls, data: dict) -> "ComplexityTestCase":
        return cls(**data)


@dataclass
class ComplexityResult:
    """Result of evaluating one test case."""
    test_id: str
    question: str
    expected: bool
    actual: bool
    passed: bool
    agent_reason: str


def load_test_cases() -> list[ComplexityTestCase]:
    """Load complexity test cases from JSONL file."""
    dataset_path = Path(__file__).parent / "datasets" / "complexity_test_cases.jsonl"

    cases = []
    with open(dataset_path, 'r') as f:
        for line in f:
            data = json.loads(line)
            cases.append(ComplexityTestCase.from_dict(data))

    return cases


def evaluate_complexity_agent(verbose: bool = True) -> dict:
    """Evaluate complexity agent on all test cases.

    Args:
        verbose: Print detailed output

    Returns:
        Dictionary with evaluation results
    """
    test_cases = load_test_cases()
    registry = DatabaseRegistry()
    results = []

    if verbose:
        print("=" * 70)
        print(" COMPLEXITY AGENT EVALUATION")
        print("=" * 70)
        print(f"Total test cases: {len(test_cases)}\n")

    for i, test_case in enumerate(test_cases, 1):
        if verbose:
            print(f"[{i}/{len(test_cases)}] {test_case.id}")
            print(f"  Question: {test_case.question}")
            print(f"  Expected: {'COMPLEX' if test_case.expected_is_complex else 'SIMPLE'}")

        try:
            # Get schema for the database
            schema = get_schema(test_case.database, registry)

            # Run complexity agent
            complexity = classify_complexity(test_case.question, schema)

            # Check if result matches expected
            passed = complexity.is_complex == test_case.expected_is_complex

            result = ComplexityResult(
                test_id=test_case.id,
                question=test_case.question,
                expected=test_case.expected_is_complex,
                actual=complexity.is_complex,
                passed=passed,
                agent_reason=complexity.reason
            )
            results.append(result)

            if verbose:
                if passed:
                    print(f"  ✓ PASSED")
                else:
                    print(f"  ✗ FAILED")
                    print(f"    Agent said: {'COMPLEX' if complexity.is_complex else 'SIMPLE'}")
                    print(f"    Reason: {complexity.reason[:80]}...")
                print()

        except Exception as e:
            if verbose:
                print(f"  ✗ ERROR: {e}\n")
            result = ComplexityResult(
                test_id=test_case.id,
                question=test_case.question,
                expected=test_case.expected_is_complex,
                actual=False,
                passed=False,
                agent_reason=f"Error: {str(e)}"
            )
            results.append(result)

    # Calculate metrics
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    failed = total - passed

    # Breakdown by expected classification
    simple_cases = [r for r in results if r.expected == False]
    complex_cases = [r for r in results if r.expected == True]

    simple_correct = sum(1 for r in simple_cases if r.passed)
    complex_correct = sum(1 for r in complex_cases if r.passed)

    # Print summary
    if verbose:
        print("=" * 70)
        print(" SUMMARY")
        print("=" * 70)
        print(f"Total cases: {total}")
        print(f"Passed: {passed} ({passed/total*100:.1f}%)")
        print(f"Failed: {failed} ({failed/total*100:.1f}%)")
        print()
        print("Breakdown:")
        print(f"  Simple questions: {simple_correct}/{len(simple_cases)} correct ({simple_correct/len(simple_cases)*100:.1f}%)")
        print(f"  Complex questions: {complex_correct}/{len(complex_cases)} correct ({complex_correct/len(complex_cases)*100:.1f}%)")
        print()

        # Show failures
        failures = [r for r in results if not r.passed]
        if failures:
            print(f"Failed cases ({len(failures)}):")
            for fail in failures:
                expected_label = "COMPLEX" if fail.expected else "SIMPLE"
                actual_label = "COMPLEX" if fail.actual else "SIMPLE"
                print(f"  - {fail.test_id}")
                print(f"    Expected: {expected_label}, Got: {actual_label}")
                print(f"    Reason: {fail.agent_reason[:60]}...")
        else:
            print("✓ All tests passed!")
        print("=" * 70)

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "accuracy": passed / total * 100 if total > 0 else 0,
        "simple_accuracy": simple_correct / len(simple_cases) * 100 if simple_cases else 0,
        "complex_accuracy": complex_correct / len(complex_cases) * 100 if complex_cases else 0,
        "results": results
    }


def main():
    """Run complexity agent evaluation."""
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate complexity agent")
    parser.add_argument("--quiet", action="store_true", help="Suppress detailed output")
    args = parser.parse_args()

    report = evaluate_complexity_agent(verbose=not args.quiet)

    # Exit with error code if tests failed
    if report["failed"] > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
