from contextlib import redirect_stdout, redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest

from vtr_leadkit import audit_records, read_records
from vtr_leadkit.cli import main

try:
    import openpyxl
except ImportError:
    openpyxl = None


class CSVTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "input.csv"

    def write(self, content):
        self.path.write_text(content, encoding="utf-8-sig")

    def test_bom_and_quoted_newline(self):
        self.write('name,phone\n"Example\nName",+12025550100\n')
        self.assertEqual(list(read_records(self.path)), [{"name": "Example\nName", "phone": "+12025550100"}])

    def test_blank_logical_row_retained(self):
        self.write("phone,email\n\n+12025550100,\n")
        result = audit_records(read_records(self.path))
        self.assertEqual(result["rows"][1]["row"], 3)
        self.assertIn("no_valid_contact", result["rows"][0]["issues"])

    def test_duplicate_headers(self):
        self.write("phone,phone\n")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            list(read_records(self.path))

    def test_ragged_rows(self):
        self.write("phone,email\n+12025550100\n")
        with self.assertRaisesRegex(ValueError, "width"):
            list(read_records(self.path))

    def test_missing_contact_header(self):
        self.write("name,country\nA,US\n")
        with self.assertRaisesRegex(ValueError, "contact column"):
            list(read_records(self.path))

    def test_cli_report_and_strict(self):
        self.write("phone,email\n+12025550100,a@example.com\nbad,a@example.com\n")
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main([str(self.path), "--strict"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout.getvalue())["summary"]["possible_duplicate_rows"], 1)

    def test_cli_success(self):
        self.write("phone,email\n+12025550100,a@example.com\n")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.path), "--strict"]), 0)

    def test_cli_exclusive_output(self):
        self.write("phone\n+12025550100\n")
        out = Path(self.temp.name) / "report.json"
        self.assertEqual(main([str(self.path), "--output", str(out)]), 0)
        previous = out.read_bytes()
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.path), "--output", str(out)]), 2)
        self.assertEqual(out.read_bytes(), previous)

    def test_bad_csv_returns_input_error(self):
        self.write('phone\n"unterminated\n')
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.path)]), 2)


@unittest.skipIf(openpyxl is None, "install excel extra to exercise XLSX")
class ExcelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "input.xlsx"

    def book(self, rows):
        book = openpyxl.Workbook()
        book.active.title = "Leads"
        for row in rows:
            book.active.append(row)
        book.save(self.path)
        book.close()

    def test_text_phone(self):
        self.book([["phone", "email"], ["+12025550100", "a@example.com"]])
        report = audit_records(read_records(self.path, sheet="Leads"))
        self.assertTrue(report["rows"][0]["phone_valid"])

    def test_numeric_phone_rejected(self):
        self.book([["phone"], [12025550100]])
        report = audit_records(read_records(self.path))
        self.assertIn("phone_not_text", report["rows"][0]["issues"])

    def test_formula_rejected(self):
        self.book([["phone"], ['=1+1']])
        with self.assertRaisesRegex(ValueError, "formula"):
            list(read_records(self.path))

    def test_missing_sheet(self):
        self.book([["phone"]])
        with self.assertRaisesRegex(ValueError, "worksheet"):
            list(read_records(self.path, sheet="Unknown"))

    def test_bad_archive(self):
        self.path.write_text("not a zip")
        with self.assertRaisesRegex(ValueError, "archive"):
            list(read_records(self.path))
