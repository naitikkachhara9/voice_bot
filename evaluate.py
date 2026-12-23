"""Recalculate per-criterion accuracy and decision counts from synthetic calls."""

import json
from collections import Counter
from pathlib import Path

from audit import Turn, review


def evaluate():
    calls = json.loads(Path(__file__).with_name("calls.json").read_text())
    totals = Counter()
    for call in calls:
        findings = review([Turn(*row) for row in call["turns"]])
        for item, expected in zip(findings, call["expected"], strict=True):
            totals["checks"] += 1
            totals["correct"] += int(item.status == expected)
            totals[item.status] += 1
            if item.status != "review":
                totals["cited"] += bool(item.evidence)
    return totals


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
