import tempfile
import unittest
from pathlib import Path
from scripts.generate_number_theory_research import generate
from research.number_theory_oracle import evaluate, verify, phi, tau, omega
from scripts.validate_number_theory_research import validate

class NumberTheoryResearchTests(unittest.TestCase):
    def test_independent_oracle_number_functions(self):
        self.assertEqual(phi(36), 12)
        self.assertEqual(tau(36), 9)
        self.assertEqual(omega(360), 3)
        self.assertTrue(verify(["GCD",84,126],42))
        self.assertEqual(evaluate(["PHI",["GCD",84,126]]), 12)

    def test_heldout_compositions_are_not_in_standard_training(self):
        with tempfile.TemporaryDirectory() as td:
            generate(Path(td),42,120,60,30,50)
            rows=[__import__('json').loads(x) for x in (Path(td)/'examples.jsonl').read_text().splitlines()]
            train={r['expression'] for r in rows if r['split']=='train'}
            ood=[r['expression'] for r in rows if r['split']=='ood_composition']
            self.assertTrue(any(x.startswith('PHI(GCD(') for x in ood))
            self.assertTrue(any(x.startswith('OMEGA(GCD(') for x in ood))
            self.assertTrue(any(x.startswith('TAU(PHI(') for x in ood))
            self.assertFalse(any(x.startswith(('PHI(GCD(','OMEGA(GCD(','TAU(PHI(')) for x in train))

    def test_corpus_validates_and_splits_are_separated(self):
        with tempfile.TemporaryDirectory() as td:
            generate(Path(td),7,120,60,30,50)
            report=validate(Path(td))
            self.assertEqual(report['status'],'PASS',report['errors'])
            self.assertGreater(report['split_counts'].get('ood_composition',0),0)
            self.assertGreater(report['split_counts'].get('ood_magnitude',0),0)

if __name__=='__main__': unittest.main()
