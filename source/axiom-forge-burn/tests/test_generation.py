import json
import tempfile
import unittest
from pathlib import Path

from axiom_forge.domains.numbers import generate_numbers
from axiom_forge.pipeline.generate import generate_dataset
from axiom_forge.pipeline.validate import validate_dataset


class GenerationTests(unittest.TestCase):
    def test_deterministic_for_same_seed(self):
        k1, e1 = generate_numbers(max_number=18, pair_limit=6, seed=42, surface_variants=1)
        k2, e2 = generate_numbers(max_number=18, pair_limit=6, seed=42, surface_variants=1)
        self.assertEqual(k1, k2)
        self.assertEqual(e1, e2)

    def test_concepts_and_task_families_present(self):
        knowledge, examples = generate_numbers(max_number=18, pair_limit=6, seed=7)
        self.assertGreaterEqual(len(knowledge), 40)
        families = {e["task_family"] for e in examples}
        self.assertIn("prime_classification", families)
        self.assertIn("hcf", families)
        self.assertIn("lcm", families)
        self.assertIn("composed_grouping", families)
        self.assertIn("composed_schedule", families)

    def test_ontology_prerequisites_form_a_valid_dag(self):
        from axiom_forge.ontology import CONCEPTS
        graph = {cid: list(prereqs) for cid, _, _, prereqs in CONCEPTS}
        self.assertTrue(all(dep in graph for deps in graph.values() for dep in deps))
        visiting, visited = set(), set()
        def visit(node):
            if node in visiting:
                raise AssertionError(f"ontology prerequisite cycle includes {node}")
            if node in visited:
                return
            visiting.add(node)
            for dep in graph[node]:
                visit(dep)
            visiting.remove(node)
            visited.add(node)
        for node in graph:
            visit(node)

    def test_zero_place_values_are_generated(self):
        _, examples = generate_numbers(max_number=60, pair_limit=6, seed=3)
        found = [e for e in examples if e["task_family"] == "place_value" and
                 e.get("oracle_case", {}).get("inputs") == {"n": 10, "position": 0}]
        self.assertTrue(found)
        self.assertEqual(found[0]["answer_value"], 0)

    def test_split_groups_do_not_cross_splits(self):
        _, examples = generate_numbers(max_number=25, pair_limit=8, seed=9, surface_variants=3)
        seen = {}
        for e in examples:
            old = seen.setdefault(e["split_group_id"], e["split"])
            self.assertEqual(old, e["split"])

    def test_full_pipeline_and_safe_sft_export(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "corpus"
            manifest = generate_dataset(out, max_number=18, pair_limit=6, seed=11, surface_variants=2)
            report = validate_dataset(out)
            self.assertEqual(report["status"], "PASS", report["errors"])
            sft_rows = [json.loads(line) for line in (out / "sft.jsonl").read_text().splitlines()]
            self.assertTrue(sft_rows)
            self.assertTrue(all(row["metadata"]["split"] == "train" for row in sft_rows))
            self.assertEqual(len(sft_rows), manifest["split_counts"]["train"])
            self.assertTrue((out / "splits" / "ood_composition.sft.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
