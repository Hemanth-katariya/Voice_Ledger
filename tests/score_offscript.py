"""Score the rule parser on the off-script sentence bank (no AI, no network).

    python tests/score_offscript.py            # accuracy by category
    python tests/score_offscript.py -v         # also list every failing sentence
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.parser import parse  # noqa: E402
from tests.offscript_sentences import SENTENCES, VENDORS, WORKERS  # noqa: E402


def _entry_problems(want: dict, got: dict) -> list[str]:
    problems = []
    for key, value in want.items():
        if key == "missing":
            if set(got.get("missing") or []) != set(value):
                problems.append(f"missing: wanted {sorted(value)}, got {got.get('missing')}")
        elif key == "attendance":
            have = [{"trade": r["trade"], "count": r["count"]} for r in got.get("attendance") or []]
            if have != value:
                problems.append(f"attendance: wanted {value}, got {have}")
        elif got.get(key) != value:
            problems.append(f"{key}: wanted {value!r}, got {got.get(key)!r}")
    return problems


def check(text: str, lang, expected: dict) -> list[str]:
    """Return what is wrong with the parser's answer; an empty list means it passed."""
    result = parse(text, language=lang, workers=WORKERS, vendors=VENDORS)
    if (result["kind"] == "question" and result["question"]["topic"] == "help"
            and expected["kind"] == "unclear"):
        result = {**result, "kind": "unclear"}   # the app treats an unplaceable question as "did not understand"
    problems = []
    if result["kind"] != expected["kind"]:
        return [f"kind: wanted {expected['kind']}, got {result['kind']}"]
    if "entries" in expected:
        wanted = expected["entries"]
        got = result["entries"]
        if len(got) != len(wanted):
            return [f"wanted {len(wanted)} entries, got {len(got)}"]
        for want, have in zip(wanted, got):
            problems += _entry_problems(want, have)
    if "question" in expected:
        for key, value in expected["question"].items():
            if (result["question"] or {}).get(key) != value:
                problems.append(f"question.{key}: wanted {value!r}, got {(result['question'] or {}).get(key)!r}")
    if "command" in expected:
        for key, value in expected["command"].items():
            if (result.get("command") or {}).get(key) != value:
                problems.append(f"command.{key}: wanted {value!r}, got {(result.get('command') or {}).get(key)!r}")
    return problems


def score():
    """Return (passed, total, by_category, failures)."""
    by_category: dict[str, list[int]] = {}
    failures = []
    for category, text, lang, expected in SENTENCES:
        problems = check(text, lang, expected)
        row = by_category.setdefault(category, [0, 0])
        row[1] += 1
        if problems:
            failures.append((category, text, problems))
        else:
            row[0] += 1
    passed = sum(r[0] for r in by_category.values())
    return passed, len(SENTENCES), by_category, failures


def main():
    passed, total, by_category, failures = score()
    width = max(len(c) for c in by_category)
    for category, (ok, n) in by_category.items():
        print(f"{category:<{width}}  {ok:>3}/{n:<3}  {100 * ok / n:5.1f}%")
    print(f"{'ALL':<{width}}  {passed:>3}/{total:<3}  {100 * passed / total:5.1f}%")
    if "-v" in sys.argv:
        print()
        for category, text, problems in failures:
            print(f"[{category}] {text}")
            for p in problems:
                print(f"    {p}")


if __name__ == "__main__":
    main()
