"""
Clarity Agent Evaluation

Simple evaluation script to test if the clarity agent correctly identifies
when questions can/cannot be answered with the available schema.
"""

import json
import sys
from pathlib import Path
from dataclasses import dataclass

# Add project to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.database import get_schema, DatabaseRegistry
from src.agents.clarity_agent import run_clarity


@dataclass
class ClarityTestCase:
    """Single test case for clarity evaluation."""
    id: str
    database: str
    question: str
    expected_enough_info: bool
    reason: str

    @classmethod
    def from_dict(cls, data: dict) -> "ClarityTestCase":
        return cls(**data)


@dataclass
class ClarityResult:
    """Result of evaluating one test case."""
    test_id: str
    question: str
    expected: bool
    actual: bool
    passed: bool
    agent_message: str


def load_test_cases() -> list[ClarityTestCase]:
    """Load clarity test cases from JSONL file."""
    dataset_path = Path(__file__).parent / "datasets" / "clarity_test_cases.jsonl"

    cases = []
    with open(dataset_path, 'r') as f:
        for line in f:
            data = json.loads(line)
            cases.append(ClarityTestCase.from_dict(data))

    return cases


def evaluate_clarity_agent(verbose: bool = True) -> dict:
    """Evaluate clarity agent on all test cases.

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
        print(" CLARITY AGENT EVALUATION")
        print("=" * 70)
        print(f"Total test cases: {len(test_cases)}\n")

    for i, test_case in enumerate(test_cases, 1):
        if verbose:
            print(f"[{i}/{len(test_cases)}] {test_case.id}")
            print(f"  Question: {test_case.question}")
            print(f"  Expected: {'CAN answer' if test_case.expected_enough_info else 'CANNOT answer'}")

        try:
            # Get schema for the database
            schema = get_schema(test_case.database, registry)

            # Run clarity agent
            clarity = run_clarity(test_case.question, schema)

            # Check if result matches expected
            passed = clarity.enough_info == test_case.expected_enough_info

            result = ClarityResult(
                test_id=test_case.id,
                question=test_case.question,
                expected=test_case.expected_enough_info,
                actual=clarity.enough_info,
                passed=passed,
                agent_message=clarity.message
            )
            results.append(result)

            if verbose:
                if passed:
                    print(f"  ✓ PASSED")
                else:
                    print(f"  ✗ FAILED")
                    print(f"    Agent said: {'CAN answer' if clarity.enough_info else 'CANNOT answer'}")
                    print(f"    Message: {clarity.message[:80]}...")
                print()

        except Exception as e:
            if verbose:
                print(f"  ✗ ERROR: {e}\n")
            result = ClarityResult(
                test_id=test_case.id,
                question=test_case.question,
                expected=test_case.expected_enough_info,
                actual=False,
                passed=False,
                agent_message=f"Error: {str(e)}"
            )
            results.append(result)

    # Calculate metrics
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    failed = total - passed

    # Breakdown by expected answer
    can_answer_cases = [r for r in results if r.expected == True]
    cannot_answer_cases = [r for r in results if r.expected == False]

    can_answer_correct = sum(1 for r in can_answer_cases if r.passed)
    cannot_answer_correct = sum(1 for r in cannot_answer_cases if r.passed)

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
        print(f"  'CAN answer' cases: {can_answer_correct}/{len(can_answer_cases)} correct")
        print(f"  'CANNOT answer' cases: {cannot_answer_correct}/{len(cannot_answer_cases)} correct")
        print()

        # Show failures
        failures = [r for r in results if not r.passed]
        if failures:
            print(f"Failed cases ({len(failures)}):")
            for fail in failures:
                print(f"  - {fail.test_id}")
                print(f"    Expected: {fail.expected}, Got: {fail.actual}")
                print(f"    Message: {fail.agent_message[:60]}...")
        else:
            print("✓ All tests passed!")
        print("=" * 70)

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "accuracy": passed / total * 100 if total > 0 else 0,
        "can_answer_accuracy": can_answer_correct / len(can_answer_cases) * 100 if can_answer_cases else 0,
        "cannot_answer_accuracy": cannot_answer_correct / len(cannot_answer_cases) * 100 if cannot_answer_cases else 0,
        "results": results
    }


def main():
    """Run clarity agent evaluation."""
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate clarity agent")
    parser.add_argument("--quiet", action="store_true", help="Suppress detailed output")
    args = parser.parse_args()

    report = evaluate_clarity_agent(verbose=not args.quiet)

    # Exit with error code if tests failed
    if report["failed"] > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
