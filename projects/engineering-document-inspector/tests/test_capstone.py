import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from capstone.compare import compare_results, compare_pdfs
from sample.make_revision_pair import generate


ROOT = Path(__file__).resolve().parents[1]


class CapstoneTests(unittest.TestCase):
    def test_real_pdf_extraction_comparison_is_conservative(self):
        with tempfile.TemporaryDirectory() as directory:
            before, after = generate(Path(directory))
            result = compare_pdfs(before, after)
            found = {(x["category"], x["label"]): x for x in result["comparisons"]}
            self.assertEqual(found[("dimensions", "overall length")]["status"], "candidate_change")
            self.assertEqual(found[("dimensions", "overall length")]["before"][0]["value"], "120 mm")
            self.assertEqual(found[("dimensions", "overall length")]["after"][0]["page"], 1)
            self.assertEqual(found[("dimensions", "width")]["status"], "one_sided_evidence")
            self.assertIsNone(found[("dimensions", "width")]["after"])
            self.assertEqual(found[("materials", "material")]["status"], "same_value")
            self.assertFalse(found[("materials", "material")]["review_required"])
            self.assertEqual(found[("tolerances", "general tolerance")]["status"], "candidate_change")

    def test_duplicate_and_unlabeled_values_require_review(self):
        candidate = {"value": "2 mm", "page": 1, "supporting_text": "Hole: 2 mm"}
        before = {"source_file": "a.pdf", "page_count": 1,
                  "fields": {"dimensions": [candidate, candidate,
                                            {"value": "3 mm", "page": 1, "supporting_text": "3 mm"}]}}
        after = {"source_file": "b.pdf", "page_count": 1,
                 "fields": {"dimensions": [candidate]}}
        result = compare_results(before, after)
        statuses = {x["status"] for x in result["comparisons"]}
        self.assertEqual(statuses, {"ambiguous_label", "unlabeled_evidence"})
        self.assertTrue(all(x["review_required"] for x in result["comparisons"]))

    def test_cli_emits_parseable_json_and_rejects_invalid_deskew(self):
        with tempfile.TemporaryDirectory() as directory:
            before, after = generate(Path(directory))
            completed = subprocess.run([sys.executable, "-m", "capstone", str(before), str(after)],
                                       cwd=ROOT, capture_output=True, text=True, check=True)
            self.assertEqual(len(json.loads(completed.stdout)["comparisons"]), 4)
            bad = subprocess.run([sys.executable, "-m", "capstone", str(before), str(after),
                                  "--auto-deskew"], cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("requires OCR", bad.stderr)


if __name__ == "__main__":
    unittest.main()
