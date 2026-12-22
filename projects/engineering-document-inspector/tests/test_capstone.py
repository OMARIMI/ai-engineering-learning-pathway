import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from capstone.compare import compare_results, compare_pdfs
from capstone.review import review_file, review_result
from sample.make_revision_pair import generate


ROOT = Path(__file__).resolve().parents[1]


class CapstoneTests(unittest.TestCase):
    def test_human_review_records_explicit_decisions_and_preserves_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before, after = generate(root)
            comparison = root / "comparison.json"
            comparison.write_text(json.dumps(compare_pdfs(before, after)), encoding="utf-8")
            original = comparison.read_bytes()
            answers = iter(["c", "Checked both printed lengths", "", "r", "Tolerance label mismatched"])
            out = root / "reviewed.json"
            reviewed = review_file(comparison, before, after, out,
                                   ask=lambda _: next(answers), show=lambda _: None)
            decisions = {x["label"]: x["decision"] for x in reviewed["comparisons"]}
            self.assertEqual(decisions, {"overall length": "evidence_confirmed",
                                         "width": "unresolved", "material": "not_reviewed",
                                         "general tolerance": "candidate_rejected"})
            self.assertEqual(comparison.read_bytes(), original)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["comparison_sha256"],
                             reviewed["comparison_sha256"])
            with self.assertRaises(FileExistsError):
                review_file(comparison, before, after, out, ask=lambda _: "", show=lambda _: None)

    def test_review_rejects_changed_pdf_and_missing_note(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before, after = generate(root)
            result = compare_pdfs(before, after)
            answers = iter(["c", "", "", ""])
            reviewed = review_result(result, ask=lambda _: next(answers), show=lambda _: None)
            self.assertEqual(reviewed["comparisons"][0]["decision"], "unresolved")
            comparison = root / "comparison.json"
            comparison.write_text(json.dumps(result), encoding="utf-8")
            after.write_bytes(after.read_bytes() + b"changed")
            with self.assertRaisesRegex(ValueError, "changed since comparison"):
                review_file(comparison, before, after, root / "reviewed.json",
                            ask=lambda _: "", show=lambda _: None)

    def test_review_cli_defaults_all_unchecked_findings_to_unresolved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before, after = generate(root)
            comparison, output = root / "comparison.json", root / "reviewed.json"
            comparison.write_text(json.dumps(compare_pdfs(before, after)), encoding="utf-8")
            completed = subprocess.run([sys.executable, "-m", "capstone.review", str(comparison),
                                        "--before", str(before), "--after", str(after),
                                        "--out", str(output)], input="\n\n\n", cwd=ROOT,
                                       capture_output=True, text=True, check=True)
            saved = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual([x["decision"] for x in saved["comparisons"]],
                             ["unresolved", "unresolved", "not_reviewed", "unresolved"])
            self.assertIn("Saved", completed.stdout)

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
