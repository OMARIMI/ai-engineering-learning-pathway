import json
from pathlib import Path
import tempfile
import unittest

from inspector import inspect_pdf
from inspector.ocr import find_tesseract, ocr_page
from research.evaluate import compare, dataset_hash, markdown_report
from research.deskew import compare_rotations, markdown_report as deskew_report


class ResearchTests(unittest.TestCase):
    def test_fixed_rotation_comparison_tracks_gains_and_regressions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clear.pdf").write_bytes(b"clear")
            (root / "rotated.pdf").write_bytes(b"rotated")
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"cases": [
                {"file": "clear.pdf", "part": "one", "condition": "clear",
                 "expected": {"materials": ["Steel"]}},
                {"file": "rotated.pdf", "part": "two", "condition": "rotated",
                 "expected": {"materials": ["Brass"]}}]}), encoding="utf-8")

            def fake_inspect(pdf, use_ocr, ocr_rotation):
                self.assertTrue(use_ocr)
                value = ("Steel" if ocr_rotation == 0 else "Wrong") if pdf.name == "clear.pdf" else (
                    "Brass" if ocr_rotation == -4 else "Wrong")
                return {"fields": {"materials": [{"value": value}]}, "warnings": []}

            result = compare_rotations(manifest, inspect=fake_inspect)
            self.assertEqual(result["runs"]["-4"]["paired_changes"]["gained"], ["rotated.pdf"])
            self.assertEqual(result["runs"]["-4"]["paired_changes"]["regressed"], ["clear.pdf"])
            self.assertEqual(result["runs"]["-4"]["by_condition"]["rotated"]["exact"], 1)
            self.assertIn("Keep the original setting", deskew_report(result))

    def test_paired_comparison_detects_gain_without_changing_truth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("a.pdf", "b.pdf"):
                (root / name).write_bytes(name.encode())
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"cases": [
                {"file": "a.pdf", "part": "a", "condition": "clear",
                 "expected": {"materials": ["Steel"]}},
                {"file": "b.pdf", "part": "b", "condition": "rotated",
                 "expected": {"materials": ["Brass"]}}]}), encoding="utf-8")

            def fake_inspect(path, use_ocr, ocr_dpi, ocr_psm):
                self.assertTrue(use_ocr)
                value = "Steel" if path.name == "a.pdf" else "Brass" if ocr_psm == 11 else "Wrong"
                if ocr_dpi == 300:
                    value = "Wrong"
                return {"fields": {"materials": [{"value": value}]}, "warnings": []}

            result = compare(manifest, inspect=fake_inspect)
            self.assertEqual(result["manifest"], "manifest.json")
            self.assertEqual(result["comparison"]["baseline"]["evaluation"]["exact_match_cases"], 1)
            self.assertEqual(result["comparison"]["sparse_text"]["paired_changes"]["gained"], ["b.pdf"])
            self.assertEqual(result["comparison"]["higher_resolution"]["paired_changes"]["regressed"], ["a.pdf"])
            self.assertIn("2/2", markdown_report(result))
            first = result["dataset_sha256"]
            (root / "b.pdf").write_bytes(b"changed")
            self.assertNotEqual(first, dataset_hash(manifest))

    def test_manifest_rejects_paths_outside_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text('{"cases":[{"file":"../secret.pdf"}]}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "inside"):
                dataset_hash(manifest)
        with self.assertRaisesRegex(ValueError, "settings"):
            ocr_page(Path("unused.pdf"), 0, "unused", dpi=90, psm=6)
        with self.assertRaisesRegex(ValueError, "rotation"):
            ocr_page(Path("unused.pdf"), 0, "unused", rotation=40)

    def test_real_ocr_setting_keeps_page_evidence(self):
        if find_tesseract() is None:
            self.skipTest("Local Tesseract required")
        source = Path(__file__).resolve().parents[1] / "sample" / "scanned_bracket.pdf"
        result = inspect_pdf(source, use_ocr=True, ocr_dpi=300, ocr_psm=6)
        self.assertEqual(result["page_count"], 1)
        self.assertEqual(result["fields"]["materials"][0]["page"], 1)
        self.assertEqual(result["fields"]["materials"][0]["method"], "ocr")


if __name__ == "__main__":
    unittest.main()
