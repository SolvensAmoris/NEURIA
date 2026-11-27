"""Regression checks for published Criptocromo AT-002 CAL-01 evidence.

These tests validate the published aggregate and DAX's clipping audit rule.
They do NOT rerun the TypeScript simulation or independently regenerate raw traces.
"""
import unittest
from dax_v46 import auditar_convergencia

# Source: SolvensAmoris/criptocromo, docs/AT-002-CAL-01-RESULTS.md
# Campaign CAL01-20261123-01; workflow run 45179854158; artifact 14821100607.
# Published: 8,907 out-of-range raw activations / 10,080 node-tick values.
PUBLISHED_CLIPPED = 8907
PUBLISHED_TOTAL = 10080
PUBLISHED_RATE = PUBLISHED_CLIPPED / PUBLISHED_TOTAL


class CriptocromoEvidenceTests(unittest.TestCase):
    def test_published_count_reproduces_reported_percentage(self):
        self.assertAlmostEqual(PUBLISHED_RATE * 100, 88.3630952381, places=8)
        self.assertEqual(round(PUBLISHED_RATE * 100, 2), 88.36)

    def test_reported_persistence_is_reclassified_as_false(self):
        result = auditar_convergencia(True, PUBLISHED_TOTAL, PUBLISHED_CLIPPED)
        self.assertFalse(result["convergencia_real"])
        self.assertEqual(result["resultado"], "PERSISTENCIA FALSA")
        self.assertGreater(result["tasa_recorte"], 0.5)

    def test_zero_clipping_does_not_trigger_false_persistence(self):
        result = auditar_convergencia(True, 10080, 0)
        self.assertTrue(result["convergencia_real"])


if __name__ == "__main__":
    unittest.main()
