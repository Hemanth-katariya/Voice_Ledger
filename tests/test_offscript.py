"""The off-script sentence bank must keep scoring well with the rule parser (no AI)."""

import unittest

from tests.offscript_sentences import SENTENCES
from tests.score_offscript import score

ACCURACY_FLOOR = 0.97   # the level reached; raise it when the parser improves


class OffscriptScoreTest(unittest.TestCase):
    def test_bank_is_big_enough(self):
        self.assertGreaterEqual(len(SENTENCES), 150)

    def test_accuracy_does_not_drop(self):
        passed, total, _by_category, failures = score()
        shown = "\n".join(f"[{c}] {t}: {'; '.join(p)}" for c, t, p in failures[:15])
        self.assertGreaterEqual(passed / total, ACCURACY_FLOOR,
                                f"{passed}/{total} understood. Failing:\n{shown}")


if __name__ == "__main__":
    unittest.main()
