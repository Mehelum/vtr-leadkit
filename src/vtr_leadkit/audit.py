"""Validate contacts conservatively; suggest duplicates without merging."""
from collections import Counter
import re
from typing import Iterable, Mapping

import phonenumbers as pn

_PHONE = re.compile(r"\+?[0-9 ().-]+\Z", re.ASCII)
_EMAIL = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\Z",
    re.ASCII,
)


def _region(value):
    """ISO 3166-1 alpha-2 region supported by libphonenumber."""
    if not isinstance(value, str):
        return None
    region = value.strip().upper()
    return region if region in pn.SUPPORTED_REGIONS else None


def normalize_phone(value, region=None):
    """Return (E.164 or None, country/region or None, issue or None).

    National numbers require explicit regional context. International numbers
    can use '+' or this toolkit's explicit '00' prefix convention.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, None, "phone_missing"
    if not isinstance(value, str):
        return None, None, "phone_not_text"
    value = value.strip()
    if len(value) > 80 or not _PHONE.fullmatch(value):
        return None, None, "phone_invalid_format"
    if value.startswith("00"):
        value = "+" + value[2:]
    context = _region(region)
    if not value.startswith("+") and not context:
        return None, None, "phone_region_required"
    try:
        number = pn.parse(value, context)
    except pn.NumberParseException:
        return None, None, "phone_invalid"
    if not pn.is_valid_number(number):
        return None, None, "phone_invalid"
    actual = pn.region_code_for_number(number)
    return pn.format_number(number, pn.PhoneNumberFormat.E164), actual, None


def normalize_email(value):
    """Lightweight ASCII syntax validation, not mailbox verification."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, "email_missing"
    if not isinstance(value, str):
        return None, "email_invalid_format"
    value = value.strip()
    if len(value) > 254 or not _EMAIL.fullmatch(value):
        return None, "email_invalid_format"
    local, domain = value.rsplit("@", 1)
    if (len(local) > 64 or local.startswith(".") or local.endswith(".")
            or ".." in local or any(
                len(label) > 63 or label.startswith("-") or label.endswith("-")
                for label in domain.split(".")
            )):
        return None, "email_invalid_format"
    # Preserve local-part case; only the domain is reliably case-insensitive.
    return local + "@" + domain.lower(), None


def audit_records(
    records: Iterable[Mapping],
    *,
    default_region=None,
    phone_column="phone",
    email_column="email",
    region_column="country",
    include_normalized=False,
):
    """Return an audit report with logical row references, never merge records.

    Normalized contact values are omitted unless explicitly requested.
    Phone and email matches are independent signals for manual review.
    """
    default = _region(default_region)
    if default_region is not None and default is None:
        raise ValueError("default region must be a supported ISO alpha-2 code")
    columns = (phone_column, email_column, region_column)
    if any(not isinstance(c, str) or not c.strip() for c in columns) or len(set(columns)) != 3:
        raise ValueError("phone, email and country column names must be distinct")
    seen_phone, seen_email = {}, {}
    counts = Counter()
    output = []
    for row_no, record in enumerate(records, start=2):
        issues = []
        raw_country = record.get(region_column)
        country_present = raw_country is not None and (
            not isinstance(raw_country, str) or bool(raw_country.strip())
        )
        explicit = _region(raw_country)
        if country_present and not explicit:
            issues.append("country_invalid")
        # Do not silently fall back when a supplied country is invalid.
        context = explicit if country_present else default
        phone, actual, phone_issue = normalize_phone(record.get(phone_column), context)
        email, email_issue = normalize_email(record.get(email_column))
        if phone_issue:
            issues.append(phone_issue)
        if email_issue:
            issues.append(email_issue)
        if phone is None and email is None:
            issues.append("no_valid_contact")
        if phone and explicit and actual and actual != "001" and actual != explicit:
            issues.append("phone_country_mismatch")
        matches = {}
        for kind, value, seen in (("phone", phone, seen_phone), ("email", email, seen_email)):
            if value is not None:
                if value in seen:
                    matches[kind] = seen[value]
                else:
                    seen[value] = row_no
        if matches:
            issues.append("possible_duplicate")
        counts.update(issues)
        item = {"row": row_no, "issues": issues, "duplicate_of": matches,
                "phone_valid": phone is not None, "email_valid": email is not None}
        if include_normalized:
            item["normalized"] = {"phone": phone, "phone_region": actual, "email": email}
        output.append(item)
    return {
        "schema_version": 1,
        "summary": {
            "total_rows": len(output),
            "rows_with_issues": sum(bool(row["issues"]) for row in output),
            "rows_with_valid_contact": sum(row["phone_valid"] or row["email_valid"] for row in output),
            "possible_duplicate_rows": counts["possible_duplicate"],
            "issue_counts": dict(sorted(counts.items())),
        },
        "rows": output,
    }
