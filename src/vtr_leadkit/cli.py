"""Command-line entry point."""
import argparse
import csv
import json
from pathlib import Path
import sys

from .audit import audit_records
from .importers import read_records


def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit local CRM lead imports; never modify input.")
    parser.add_argument("input", type=Path, help="UTF-8 CSV or XLSX file")
    parser.add_argument("--default-region", help="ISO alpha-2 region for national numbers (e.g. IN)")
    parser.add_argument("--phone-column", default="phone")
    parser.add_argument("--email-column", default="email")
    parser.add_argument("--region-column", default="country")
    parser.add_argument("--sheet", help="XLSX worksheet name; defaults to first")
    parser.add_argument("--output", type=Path, help="New JSON file, defaults to stdout; never overwrites")
    parser.add_argument("--include-normalized", action="store_true",
                        help="Include sensitive normalized phone/email values in report")
    parser.add_argument("--strict", action="store_true",
                        help="Exit 1 if any rows need review; report is still written")
    args = parser.parse_args(argv)
    if args.output is not None and args.output.resolve() == args.input.resolve():
        parser.error("output must not be the input file")
    try:
        rows = read_records(args.input, phone_column=args.phone_column,
                            email_column=args.email_column, sheet=args.sheet)
        report = audit_records(rows, default_region=args.default_region,
                               phone_column=args.phone_column, email_column=args.email_column,
                               region_column=args.region_column,
                               include_normalized=args.include_normalized)
        payload = json.dumps(report, indent=2, ensure_ascii=True) + "\n"
        if args.output is None:
            sys.stdout.write(payload)
        else:
            # Exclusive create avoids accidental overwrites; restrict mode on POSIX.
            import os
            fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(payload)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"leadkit: {exc}", file=sys.stderr)
        return 2
    return int(args.strict and report["summary"]["rows_with_issues"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
