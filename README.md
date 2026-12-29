# VTR LeadKit

Local-first lead import auditing for small businesses and CRM developers.
LeadKit identifies invalid phone and email formats, missing contact information,
country mismatches, and possible duplicate records before a CRM import.

**Status:** initial 0.1.0 implementation, not yet an established or production-certified
project. Feedback and reproducible bug reports are welcome.

## Why use it?

- Normalize valid international and national phone numbers to E.164 using
  libphonenumber metadata through the `phonenumbers` Python package.
- Require an explicit country context for national numbers rather than guessing.
- Compare normalized phones and conservatively normalized emails for possible duplicates.
- Read UTF-8 CSV and optional XLSX locally, with configurable columns.
- Generate JSON review reports with counts, issue codes and record references.
- Omit contact values by default. No network requests, CRM connection, or automatic
  deletion, merging, messaging, consent verification or lead upload.

## Install

Requires Python 3.10 or newer. Clone the repository and install from source:

```sh
git clone https://github.com/Mehelum/vtr-leadkit.git
cd vtr-leadkit
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install ".[excel]"
```

For CSV-only use, omit the `[excel]` extra. This project is not currently published on PyPI.

## Run

```sh
vtr-leadkit examples/synthetic-leads.csv --output review.json
```

The sample uses illustrative fictional records and reserved example email domains.
It contains five rows; two are flagged as possible duplicates, and three rows
have at least one review issue.

Use national numbers with an explicit default region:

```sh
vtr-leadkit leads.csv --default-region IN --output review.json
```

For a workbook with custom columns:

```sh
vtr-leadkit leads.xlsx --sheet Leads --phone-column Mobile --email-column Email --region-column Country --default-region IN --output review.json
```

Set `--include-normalized` only when normalized contact values are required.
That makes the JSON sensitive personal data. Store it securely, restrict access,
and never commit real data or private reports to a public repository.

Use `--strict` in an import gate: exit code 1 means at least one row has
review issues, code 0 means no review issues in strict mode (or successful
audit in normal mode), and code 2 means input/argument failure.

The tool does not overwrite input or existing report files. Output is JSON, not
a cleaned CSV or XLSX; downstream systems can consume it after manual review.

## Data format and semantics

- Header row first; column names are case-sensitive after whitespace trimming.
  Defaults: `phone`, `email`, `country`. At least one contact column is required.
- Phone values should be text, with `+` for an international number. A leading
  `00` is explicitly treated as international by this toolkit; other dialing
  prefixes, vanity numbers and extensions are not supported.
- Country is an ISO alpha-2 region such as IN, GB or US. An invalid supplied
  country does not silently fall back to the default. Shared calling codes
  may span multiple regions; mismatch is a review signal, not proof of an error.
- Excel users must preserve phone cells as text: lost zeros and precision cannot
  be reconstructed. Formulas are rejected; export static values first.
- Phone validity means the number matches numbering-plan metadata, not that it
  is active, correct for a specific person, or reachable.
- Email validation is basic ASCII syntax only; internationalized addresses and
  quoted local parts are unsupported. Only domain case is normalized.
- Matches use exact normalized identifiers and point to the first matching
  record for each independent key. They are candidates for review, not confirmed
  identities. Conflicting keys may refer to different people; do not auto-merge.
- Row IDs start at 2 (first data record). CSV multi-line quoted values count as
  one record rather than multiple physical lines. Interior blank rows are retained.
- Missing phone or email is reported even when the other contact channel is valid.
- Input limits: 25 MiB file, 100,000 data records, 100 columns, 32,768 text
  characters per cell; XLSX expansion is additionally capped at 100 MiB and
  2,000 archive entries. Files are not processed as a hostile-input sandbox.
  Use trusted local exports only.

## Python API

```python
from vtr_leadkit import audit_records, read_records

report = audit_records(
    read_records("leads.csv"),
    default_region="IN",
)
print(report["summary"])
```

## Development

```sh
python -m pip install ".[excel]"
python -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).
Licensed under [MIT](LICENSE).
