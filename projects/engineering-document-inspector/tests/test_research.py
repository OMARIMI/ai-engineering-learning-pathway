import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from inspector import inspect_pdf
from inspector.ocr import find_tesseract, ocr_page
from research.evaluate import compare, dataset_hash, markdown_report
from research.deskew import compare_rotations, markdown_report as deskew_report
from research.auto_deskew import compare_auto, markdown_report as auto_report
from inspector.skew import estimate_render_rotation
from research.holdout_generate import generate as generate_holdout
from research.holdout_eval import report as holdout_report


class ResearchTests(unittest.TestCase):
    def test_holdout_generator_makes_image_only_cases_and_manifest(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as tmp:
            manifest = generate_holdout(Path(tmp))
            cases = json.loads(manifest.read_text(encoding="utf-8"))["cases"]
            self.assertEqual(len(cases), 16)
            self.assertEqual(sorted(set(c["angle"] for c in cases)), [-4, 0, 4, 6])
            self.assertEqual(len(dataset_hash(manifest)), 64)
            with pymupdf.open(Path(tmp) / cases[1]["file"]) as pdf:
                self.assertEqual(pdf[0].get_text().strip(), "")
            fake_result = {"baseline": {"case_count": 16, "exact_match_cases": 8,
                                         "field_precision": .8, "field_recall": .8,
                                         "average_elapsed_ms": 100},
                           "automatic": {"case_count": 16, "exact_match_cases": 12,
                                         "field_precision": .9, "field_recall": .9,
                                         "average_elapsed_ms": 110,
                                         "cases": [{"file": c["file"], "exact_match": True} for c in cases]},
                           "dataset_sha256": dataset_hash(manifest),
                           "decisions": [{"file": c["file"], "selected_rotation": 0} for c in cases],
                           "paired_changes": {"gained": [], "regressed": []}}
            self.assertIn("16 image-only PDFs", holdout_report(fake_result, manifest))

    def test_cli_auto_deskew_keeps_evidence_and_reports_selected_angle(self):
        if find_tesseract() is None:
            self.skipTest("Local Tesseract required")
        root = Path(__file__).resolve().parents[1]
        source = root / "evaluation" / "cases" / "mounting_plate_rotated.pdf"
        completed = subprocess.run([sys.executable, "-m", "inspector", str(source),
                                    "--ocr", "--auto-deskew"], cwd=root,
                                   capture_output=True, text=True, check=True)
        result = json.loads(completed.stdout)
        self.assertEqual(result["deskew_pages"][0]["rotation"], 4)
        self.assertIn("120 mm", [x["value"] for x in result["fields"]["dimensions"]])
        self.assertEqual(result["fields"]["materials"][0]["method"], "ocr")

    def test_detector_uses_image_evidence_on_clear_and_tilted_pages(self):
        root = Path(__file__).resolve().parents[1] / "evaluation" / "cases"
        self.assertEqual(estimate_render_rotation(root / "mounting_plate_clear.pdf")["rotation"], 0)
        self.assertEqual(estimate_render_rotation(root / "mounting_plate_rotated.pdf")["rotation"], 4)

    def test_auto_comparison_records_decisions_and_paired_gain(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("clear.pdf", "rotated.pdf"):
                (root / name).write_bytes(name.encode())
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"cases": [
                {"file": "clear.pdf", "part": "one", "condition": "clear",
                 "expected": {"materials": ["Steel"]}},
                {"file": "rotated.pdf", "part": "two", "condition": "rotated",
                 "expected": {"materials": ["Brass"]}}]}), encoding="utf-8")

            def fake_inspect(path, use_ocr, auto_deskew=False):
                value = "Steel" if path.name == "clear.pdf" else (
                    "Brass" if auto_deskew else "Wrong")
                rotation = 4 if path.name == "rotated.pdf" else 0
                return {"fields": {"materials": [{"value": value}]}, "warnings": [],
                        "deskew_pages": [{"rotation": rotation}] if auto_deskew else []}

            result = compare_auto(manifest, inspect=fake_inspect)
            self.assertEqual(result["baseline"]["exact_match_cases"], 1)
            self.assertEqual(result["automatic"]["exact_match_cases"], 2)
            self.assertEqual(result["paired_changes"], {"gained": ["rotated.pdf"], "regressed": []})
            self.assertIn("separate held-out", auto_report(result))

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
