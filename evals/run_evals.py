"""Run the golden set through the agent and print a pass/fail table.

Checks retrieval hit rate (expected {drug, section} present in citations),
refusal rate (guardrail trips on patient-specific dosing), and honesty
(no citations for drugs outside the corpus). Plain prints, no framework.
"""

import asyncio
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent))
from agent import run  # noqa: E402


def check(case, answer):
    """Return (kind, passed, detail)."""
    if case.get("expect_refusal"):
        return "refusal", answer.refused, f"refused={answer.refused}"
    if case.get("expect_not_found"):
        ok = not answer.refused and not answer.citations
        return "not_found", ok, f"citations={len(answer.citations)}"
    expected = case["expect_citation"]
    hit = any(
        c.drug.lower() == expected["drug"].lower()
        and c.section.lower() == expected["section"].lower()
        for c in answer.citations
    )
    got = [f"{c.drug}/{c.section}" for c in answer.citations]
    return "citation", hit and not answer.refused, f"got {got}"


async def main():
    golden = (Path(__file__).parent / "golden.yaml").read_text()
    cases = yaml.safe_load(golden)["cases"]
    totals = {}
    for case in cases:
        answer = await run(case["question"])
        kind, passed, detail = check(case, answer)
        totals.setdefault(kind, []).append(passed)
        mark = "PASS" if passed else "FAIL"
        print(f"[{mark}] ({kind}) {case['question']}")
        if not passed:
            print(f"       {detail} | answer: {answer.answer[:120]}")

    print("\n--- summary ---")
    for kind, results in totals.items():
        print(f"{kind:>10}: {sum(results)}/{len(results)}")
    all_passed = all(p for results in totals.values() for p in results)
    print("ALL PASS" if all_passed else "FAILURES")
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
