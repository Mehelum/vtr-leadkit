import unittest

from vtr_leadkit import audit_records, normalize_email, normalize_phone


class PhoneTests(unittest.TestCase):
    def test_international(self):
        self.assertEqual(normalize_phone("+1 (202) 555-0100"), ("+12025550100", "US", None))

    def test_national_explicit_region(self):
        self.assertEqual(normalize_phone("020 7946 0123", "GB"), ("+442079460123", "GB", None))

    def test_00_prefix(self):
        self.assertEqual(normalize_phone("00442079460123")[0], "+442079460123")

    def test_no_inference_from_national_number(self):
        self.assertEqual(normalize_phone("2025550100")[2], "phone_region_required")

    def test_reject_numeric_input(self):
        self.assertEqual(normalize_phone(12025550100)[2], "phone_not_text")

    def test_invalid_number(self):
        self.assertEqual(normalize_phone("+123")[2], "phone_invalid")

    def test_unknown_country_code(self):
        self.assertEqual(normalize_phone("+99912345678")[2], "phone_invalid")

    def test_vanity_or_embedded_text_rejected(self):
        for v in ("Call +12025550100", "+1-800-FLOWERS", "+12025550100 ext 12"):
            with self.subTest(value=v):
                self.assertEqual(normalize_phone(v)[2], "phone_invalid_format")

    def test_missing(self):
        self.assertEqual(normalize_phone("  ")[2], "phone_missing")


class EmailTests(unittest.TestCase):
    def test_domain_case(self):
        self.assertEqual(normalize_email(" Test@EXAMPLE.COM "), ("Test@example.com", None))

    def test_invalid(self):
        for v in ("foo", "a..b@example.com", ".a@example.com", "a@-example.com", 12):
            with self.subTest(value=v):
                self.assertEqual(normalize_email(v)[1], "email_invalid_format")

    def test_missing(self):
        self.assertEqual(normalize_email(None)[1], "email_missing")


class AuditTests(unittest.TestCase):
    def test_duplicate_signals_independent(self):
        rows = [{"phone": "+12025550100", "email": "a@example.com"},
                {"phone": "+442079460123", "email": "b@example.com"},
                {"phone": "2025550100", "country": "US", "email": "b@EXAMPLE.COM"}]
        report = audit_records(rows)
        self.assertEqual(report["rows"][2]["duplicate_of"], {"phone": 2, "email": 3})
        self.assertEqual(report["summary"]["possible_duplicate_rows"], 1)

    def test_first_anchor_not_overwritten(self):
        report = audit_records([{"phone": "+12025550100"}] * 3)
        self.assertEqual(report["rows"][2]["duplicate_of"], {"phone": 2})

    def test_invalid_contacts_not_duplicates(self):
        report = audit_records([{"phone": "bad", "email": "bad"}] * 2)
        self.assertEqual(report["summary"]["possible_duplicate_rows"], 0)
        self.assertIn("no_valid_contact", report["rows"][1]["issues"])

    def test_default_redaction(self):
        report = audit_records([{"name": "Unshared", "phone": "+12025550100", "email": "a@example.com"}])
        self.assertNotIn("Unshared", str(report))
        self.assertNotIn("+12025550100", str(report))
        self.assertNotIn("a@example.com", str(report))

    def test_opt_in_normalization(self):
        report = audit_records([{"phone": "02079460123"}], default_region="GB", include_normalized=True)
        self.assertEqual(report["rows"][0]["normalized"]["phone"], "+442079460123")

    def test_invalid_explicit_country_no_fallback(self):
        report = audit_records([{"country": "XX", "phone": "2025550100"}], default_region="US")
        self.assertIn("country_invalid", report["rows"][0]["issues"])
        self.assertIn("phone_region_required", report["rows"][0]["issues"])

    def test_country_mismatch_is_review_signal(self):
        report = audit_records([{"country": "GB", "phone": "+12025550100"}])
        self.assertIn("phone_country_mismatch", report["rows"][0]["issues"])
        self.assertTrue(report["rows"][0]["phone_valid"])

    def test_invalid_default_country(self):
        with self.assertRaises(ValueError):
            audit_records([], default_region="ZZ")

    def test_custom_columns(self):
        report = audit_records([{"Mobile": "+12025550100"}], phone_column="Mobile")
        self.assertTrue(report["rows"][0]["phone_valid"])

    def test_email_local_part_case_not_collapsed(self):
        report = audit_records([{"email": "A@example.com"}, {"email": "a@example.com"}])
        self.assertEqual(report["summary"]["possible_duplicate_rows"], 0)

    def test_empty(self):
        self.assertEqual(audit_records([])["summary"]["total_rows"], 0)
