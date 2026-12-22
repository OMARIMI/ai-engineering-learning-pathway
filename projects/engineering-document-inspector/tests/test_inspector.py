import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from pypdf import PdfWriter

from inspector import inspect_pdf
from inspector.image_input import inspect_image
from inspector.validate import validate_result
from inspector.vision import inspect_vision_page, ask_local_model
from inspector.review import review_result
from inspector.ocr import find_tesseract
from evaluation.evaluate import evaluate


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "sample" / "sample_spec.pdf"
ILLUSTRATED = ROOT / "sample" / "illustrated_bracket.pdf"
SCANNED = ROOT / "sample" / "scanned_bracket.pdf"
EQUIPMENT = ROOT / "sample" / "equipment_label.pdf"
SCANNED_EQUIPMENT = ROOT / "sample" / "scanned_equipment_label.pdf"
TABLE_DIAGRAM = ROOT / "sample" / "table_diagram.pdf"
SCANNED_TABLE_DIAGRAM = ROOT / "sample" / "scanned_table_diagram.pdf"
IMAGE = ROOT / "sample" / "illustrated_bracket.png"
JPEG = ROOT / "sample" / "illustrated_bracket.jpg"


class InspectorTests(unittest.TestCase):
    def test_cad_shorthand_requires_explicit_page_unit(self):
        import pymupdf
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cad.pdf"
            with pymupdf.open() as pdf:
                page = pdf.new_page()
                page.insert_text((60, 80), "DIA 2.500 x 3.250 LONG")
                page.insert_text((60, 110), "ALL DIMENSIONS IN INCHES.")
                pdf.save(path)
            result = inspect_pdf(path)
            self.assertEqual([(x["value"], x["label"], x["unit"])
                              for x in result["fields"]["dimensions"]],
                             [("2.500", "diameter", "in"), ("3.250", "length", "in")])
            self.assertEqual(validate_result(result), [])
            with pymupdf.open() as pdf:
                page = pdf.new_page()
                page.insert_text((60, 80), "DIA 2.500 x 3.250 LONG")
                pdf.save(Path(tmp) / "no_units.pdf")
            self.assertIsNone(inspect_pdf(Path(tmp) / "no_units.pdf")["fields"]["dimensions"])

    def test_png_input_uses_real_local_ocr_and_validates(self):
        if find_tesseract() is None:
            self.skipTest("Real OCR requires locally installed Tesseract")
        result = inspect_image(IMAGE)
        self.assertEqual(result["source_file"], IMAGE.name)
        self.assertEqual(result["source_type"], "image")
        self.assertEqual(result["page_count"], 1)
        self.assertEqual(result["fields"]["materials"][0]["value"], "Aluminum 6061-T6")
        self.assertEqual(validate_result(result), [])

    def test_jpeg_input_uses_real_local_ocr(self):
        if find_tesseract() is None:
            self.skipTest("Real OCR requires locally installed Tesseract")
        result = inspect_image(JPEG)
        self.assertEqual(result["source_file"], JPEG.name)
        self.assertEqual(len(result["fields"]["dimensions"]), 4)
        self.assertEqual(validate_result(result), [])

    def test_validator_rejects_bad_page_evidence_and_unit(self):
        result = inspect_pdf(EQUIPMENT)
        self.assertEqual(validate_result(result), [])
        result["fields"]["model_numbers"][0]["page"] = 2
        result["fields"]["ratings"][0]["supporting_text"] = "No evidence here"
        result["fields"]["ratings"][0]["unit"] = "kg"
        errors = validate_result(result)
        self.assertTrue(any("outside" in x for x in errors))
        self.assertTrue(any("absent" in x for x in errors))
        self.assertTrue(any("unit" in x for x in errors))

    def test_cli_image_reports_timing_and_valid_json(self):
        if find_tesseract() is None:
            self.skipTest("Real OCR requires locally installed Tesseract")
        completed = subprocess.run([sys.executable, "-m", "inspector", str(IMAGE), "--timing"],
                                   cwd=ROOT, capture_output=True, text=True, check=True)
        result = json.loads(completed.stdout)
        self.assertGreater(result["elapsed_ms"], 0)
        self.assertEqual(validate_result(result), [])

    def test_illustrated_and_scanned_example_agree_on_specifications(self):
        import pymupdf

        with pymupdf.open(SCANNED) as pdf:
            self.assertEqual(len(pdf), 1)
            self.assertEqual(pdf[0].get_text().strip(), "")
        expected = inspect_pdf(ILLUSTRATED)["fields"]
        tesseract = find_tesseract()
        if tesseract is None:
            self.skipTest("Real OCR comparison requires locally installed Tesseract")
        actual = inspect_pdf(SCANNED, use_ocr=True)
        for category in ("dimensions", "materials", "tolerances"):
            self.assertEqual(
                [item["value"] for item in actual["fields"][category]],
                [item["value"] for item in expected[category]],
            )
            self.assertTrue(all(item["method"] == "ocr" for item in actual["fields"][category]))
        self.assertIn("verify all values", actual["warnings"][0])

    def test_sample_preserves_values_pages_and_evidence(self):
        result = inspect_pdf(SAMPLE)
        self.assertEqual(result["page_count"], 2)
        fields = result["fields"]
        self.assertEqual(
            [(x["value"], x["page"]) for x in fields["materials"]],
            [("Aluminum 6061-T6", 1)],
        )
        self.assertIn(("120 mm", 1), [(x["value"], x["page"]) for x in fields["dimensions"]])
        self.assertIn(("Ø8 mm", 2), [(x["value"], x["page"]) for x in fields["dimensions"]])
        self.assertIn(("±0.2 mm", 2), [(x["value"], x["page"]) for x in fields["tolerances"]])
        self.assertTrue(
            all(x["value"] in x["supporting_text"] for values in fields.values() for x in (values or []))
        )

    def test_blank_page_reports_unreadable_and_nulls(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "blank.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=612, height=792)
            with path.open("wb") as stream:
                writer.write(stream)
            result = inspect_pdf(path)
        self.assertTrue(all(value is None for value in result["fields"].values()))
        self.assertIn("image-only content is not inspected", result["warnings"][0])

    def test_rejects_missing_or_wrong_type(self):
        with self.assertRaises(FileNotFoundError):
            inspect_pdf(ROOT / "sample" / "not-here.pdf")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notes.txt"
            path.write_text("Material: Steel", encoding="utf-8")
            with self.assertRaises(ValueError):
                inspect_pdf(path)

    def test_cli_emits_json(self):
        completed = subprocess.run(
            [sys.executable, "-m", "inspector", str(SAMPLE)],
            cwd=ROOT, capture_output=True, text=True, check=True
        )
        result = json.loads(completed.stdout)
        self.assertEqual(result["source_file"], SAMPLE.name)
        self.assertEqual(result["page_count"], 2)

    def test_ocr_fallback_keeps_page_evidence_and_marks_method(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scan.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=612, height=792)
            with path.open("wb") as stream:
                writer.write(stream)
            with patch("inspector.extract.find_tesseract", return_value="fake-tesseract"), patch(
                "inspector.extract.ocr_page",
                return_value="Material: Steel 1018\nHole diameter: Ø8 mm\nTolerance: ±0.1 mm",
            ):
                result = inspect_pdf(path, use_ocr=True, show_ocr_text=True)
        self.assertEqual(result["fields"]["materials"][0]["value"], "Steel 1018")
        self.assertEqual(result["fields"]["materials"][0]["page"], 1)
        self.assertEqual(result["fields"]["materials"][0]["method"], "ocr")
        self.assertIn("verify all values", result["warnings"][0])
        self.assertIn("Material: Steel 1018", result["ocr_text"][0]["text"])

    def test_split_ocr_tolerance_is_not_a_dimension_or_complete_tolerance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scan.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=612, height=792)
            with path.open("wb") as stream:
                writer.write(stream)
            with patch("inspector.extract.find_tesseract", return_value="fake"), patch(
                "inspector.extract.ocr_page",
                return_value="Width: 40 mm\nGeneral tolerance: +/-\n0.2 mm",
            ):
                result = inspect_pdf(path, use_ocr=True)
        self.assertEqual([x["value"] for x in result["fields"]["dimensions"]], ["40 mm"])
        self.assertIsNone(result["fields"]["tolerances"])
        self.assertTrue(any("split tolerance" in item for item in result["warnings"]))

    def test_ocr_requires_local_engine(self):
        with patch("inspector.extract.find_tesseract", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "Tesseract was not found"):
                inspect_pdf(SAMPLE, use_ocr=True)

    def test_rendered_page_is_passed_as_png_to_ocr_engine(self):
        from inspector.ocr import ocr_page
        from subprocess import CompletedProcess

        with patch("inspector.ocr.subprocess.run") as run:
            run.return_value = CompletedProcess([], 0, b"Material: Steel", b"")
            text = ocr_page(SAMPLE, 0, "fake-tesseract")
        self.assertEqual(text, "Material: Steel")
        self.assertTrue(run.call_args.kwargs["input"].startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(run.call_args.args[0][-2:], ["--psm", "6"])

    def test_vision_page_preserves_evidence_and_null_for_missing_category(self):
        answer = {"candidates": [
            {"category": "dimensions", "value": "1/8 in", "supporting_text": "Hole 1 diameter: 1/8 in"},
            {"category": "materials", "value": "steel", "supporting_text": "illegible"},
            {"category": "tolerances", "value": "0.1 mm", "supporting_text": "Tolerance: 0.1 mm"},
        ], "unclear_fields": ["Hole 2 diameter"]}
        with patch("inspector.vision.ask_local_model", return_value=answer) as ask:
            result = inspect_vision_page(SAMPLE, page=2, crop_top=0.4)
        self.assertTrue(ask.call_args.args[0].startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(result["fields"]["dimensions"][0]["page"], 2)
        self.assertEqual(result["fields"]["materials"], None)
        self.assertEqual(result["unclear_fields"], ["Hole 2 diameter"])
        self.assertIn("unverified", result["warnings"][0])

    def test_vision_invalid_page_and_response_rejected(self):
        with self.assertRaisesRegex(ValueError, "--page"):
            inspect_vision_page(SAMPLE, page=3)
        with self.assertRaisesRegex(ValueError, "--crop-top"):
            inspect_vision_page(SAMPLE, crop_top=0)
        with patch("inspector.vision.ask_local_model", return_value={"candidates": []}):
            with self.assertRaisesRegex(RuntimeError, "omitted"):
                inspect_vision_page(SAMPLE)

    def test_angles_are_dimensions_and_unrelated_form_fields_are_ignored(self):
        answer = {"candidates": [
            {"category": "tolerances", "value": "45°", "supporting_text": "Hole 1: Mitre (degrees) 45°"},
            {"category": "tolerances", "value": "30°", "supporting_text": "Hole 2: Bevel (degrees) 30°"},
            {"category": "tolerances", "value": "±1°", "supporting_text": "Angular tolerance: ±1°"},
        ], "unclear_fields": ["Name", "Period", "Initials", "Hole 1 depth"]}
        with patch("inspector.vision.ask_local_model", return_value=answer):
            result = inspect_vision_page(SAMPLE)
        self.assertEqual([x["value"] for x in result["fields"]["dimensions"]], ["45°", "30°"])
        self.assertEqual(result["fields"]["tolerances"][0]["value"], "±1°")
        self.assertEqual(result["unclear_fields"], ["Hole 1 depth"])

    def test_local_vision_request_uses_loopback_and_image(self):
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value = response
        with patch("inspector.vision.urllib.request.urlopen", return_value=response) as opener, patch(
            "inspector.vision.json.load", return_value={"message": {"content": '{"candidates":[],"unclear_fields":[]}'}}
        ):
            result = ask_local_model(b"\x89PNG", "qwen3-vl:4b-instruct")
        request = opener.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/chat")
        self.assertEqual(payload["messages"][0]["images"], ["iVBORw=="])
        self.assertEqual(result["candidates"], [])

    def test_review_keeps_only_approved_and_explicit_manual_values(self):
        source = {"source_file": "scan.pdf", "page_count": 2, "fields": {
            "dimensions": [
                {"value": "45°", "page": 1, "supporting_text": "Mitre 45°", "method": "local_vision"},
                {"value": "90 mm", "page": 2, "supporting_text": "Width 90 mm", "method": "local_vision"},
            ], "materials": None, "tolerances": None}}
        answers = iter(["y", "n", "d", "Hole diameter", "1/8 in", "1",
                        "Hole diameter: 1/8 in", "y", ""])
        result = review_result(source, ask=lambda _: next(answers), show=lambda _: None)
        self.assertEqual([x["value"] for x in result["fields"]["dimensions"]], ["45°", "1/8 in"])
        self.assertEqual(result["fields"]["materials"], None)
        self.assertEqual(result["rejected_candidates"][0]["value"], "90 mm")
        self.assertEqual(result["fields"]["dimensions"][1]["method"], "manual_transcription")
        self.assertEqual(result["review_status"], "user_review_recorded")

    def test_review_requires_page_and_does_not_invent_blank_input(self):
        source = {"page_count": 1, "fields": {"dimensions": None}}
        answers = iter(["d", "Hole 1 depth", "", "1", "", ""])
        result = review_result(source, ask=lambda _: next(answers), show=lambda _: None)
        self.assertTrue(all(value is None for value in result["fields"].values()))
        with self.assertRaisesRegex(ValueError, "invalid value"):
            review_result({"page_count": 1, "fields": {"dimensions": [
                {"value": "4 mm", "page": 3, "supporting_text": "4 mm"}]}}, show=lambda _: None)

    def test_evaluator_reports_misses_and_unexpected_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(json.dumps({"cases": [{"file": "scan.pdf", "part": "test",
                "condition": "rotated", "expected": {"dimensions": ["8 mm"],
                "materials": ["Steel"], "tolerances": []}}]}), encoding="utf-8")
            def fake_inspect(_path, use_ocr):
                self.assertTrue(use_ocr)
                return {"fields": {"dimensions": [{"value": "8mm"}],
                                   "materials": [{"value": "Steel"}], "tolerances": None},
                        "warnings": ["verify"]}
            result = evaluate(manifest, inspect=fake_inspect)
            self.assertEqual(result["exact_match_cases"], 0)
            self.assertEqual(result["field_totals"], {"expected": 2, "found": 2, "correct": 1})
            self.assertEqual(result["cases"][0]["categories"]["dimensions"]["missed"], ["8 mm"])
            manifest.write_text(json.dumps({"cases": [{"file": "../outside.pdf",
                "part": "x", "condition": "clear", "expected": {}}]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "inside"):
                evaluate(manifest, inspect=fake_inspect)

    def test_equipment_label_extracts_only_visible_values_and_flags_blank_rating(self):
        result = inspect_pdf(EQUIPMENT, include_text=True)
        self.assertEqual(result["fields"]["model_numbers"][0]["value"], "MX-240")
        ratings = result["fields"]["ratings"]
        self.assertEqual([(x["value"], x["unit"]) for x in ratings],
                         [("24 V DC", "V"), ("2 A", "A"), ("48 W", "W")])
        self.assertEqual(result["fields"]["warning_labels"][0]["value"],
                         "Disconnect power before service")
        self.assertEqual(result["fields"]["materials"][0]["value"], "Aluminum housing")
        self.assertEqual(result["fields"]["dimensions"], None)
        self.assertEqual(result["fields"]["tolerances"], None)
        self.assertEqual(result["fields"]["model_numbers"][0]["confidence"], None)
        self.assertEqual(result["unclear_fields"], ["Page 1: Input rating has no readable value"])
        self.assertIn("Input rating:", result["visible_text"][0]["text"])

    def test_scanned_equipment_preserves_ocr_literal_and_unit(self):
        if find_tesseract() is None:
            self.skipTest("Real OCR requires locally installed Tesseract")
        result = inspect_pdf(SCANNED_EQUIPMENT, use_ocr=True)
        self.assertEqual(result["fields"]["model_numbers"][0]["value"], "MX-240")
        self.assertIn(("2A", "A"), [(x["value"], x["unit"]) for x in result["fields"]["ratings"]])
        self.assertEqual(result["fields"]["warning_labels"][0]["method"], "ocr")
        self.assertEqual(result["unclear_fields"], ["Page 1: Input rating has no readable value"])

    def test_table_diagram_extracts_visible_labels_without_inferred_dimensions(self):
        result = inspect_pdf(TABLE_DIAGRAM)
        self.assertEqual(result["fields"]["model_numbers"][0]["value"], "PC-12")
        self.assertEqual([x["value"] for x in result["fields"]["ratings"]],
                         ["12 V DC", "3 A", "36 W"])
        self.assertEqual(result["fields"]["dimensions"], None)
        self.assertEqual(result["fields"]["warning_labels"][0]["page"], 1)
        if find_tesseract() is None:
            self.skipTest("Real OCR requires locally installed Tesseract")
        scanned = inspect_pdf(SCANNED_TABLE_DIAGRAM, use_ocr=True)
        self.assertEqual(scanned["fields"]["model_numbers"][0]["value"], "PC-12")
        self.assertEqual(scanned["fields"]["dimensions"], None)
        self.assertEqual(scanned["fields"]["ratings"][1]["value"], "3A")


if __name__ == "__main__":
    unittest.main()
