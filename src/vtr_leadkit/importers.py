"""Bounded readers for local, trusted CSV and XLSX lead files."""
import csv
from pathlib import Path
from zipfile import ZipFile, BadZipFile

MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_XLSX_BYTES = 100 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLUMNS = 100
MAX_CELL_CHARS = 32_768


def _headers(values, required):
    if not values or len(values) > MAX_COLUMNS:
        raise ValueError("missing headers or too many columns")
    if any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError("headers must be nonempty text")
    headers = [value.strip() for value in values]
    if len(headers) != len(set(headers)):
        raise ValueError("duplicate column names")
    if not required.intersection(headers):
        raise ValueError("at least one configured contact column is required")
    return headers


def _record(headers, values):
    if len(values) != len(headers):
        raise ValueError("record width does not match header width")
    if any(isinstance(value, str) and len(value) > MAX_CELL_CHARS for value in values):
        raise ValueError("cell exceeds maximum length")
    return dict(zip(headers, values))


def _csv_records(path, required):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        headers = _headers(next(reader, []), required)
        for index, values in enumerate(reader, 1):
            if index > MAX_ROWS:
                raise ValueError("file exceeds row limit")
            if not values:
                values = [""] * len(headers)
            yield _record(headers, values)


def _xlsx_records(path, required, sheet):
    # Limit archive expansion before opening. This is not a security sandbox.
    try:
        with ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) > 2000 or sum(item.file_size for item in entries) > MAX_XLSX_BYTES:
                raise ValueError("workbook archive exceeds limits")
    except BadZipFile:
        raise ValueError("invalid XLSX archive") from None
    try:
        import openpyxl
    except ImportError:
        raise ValueError("XLSX support requires installation with the excel extra") from None
    try:
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=False, keep_links=False)
    except (BadZipFile, KeyError, openpyxl.utils.exceptions.InvalidFileException):
        raise ValueError("invalid or unsupported XLSX workbook") from None
    try:
        if sheet is not None and sheet not in workbook.sheetnames:
            raise ValueError("requested worksheet not found")
        worksheet = workbook[sheet] if sheet is not None else workbook[workbook.sheetnames[0]]
        if (worksheet.max_row or 0) > MAX_ROWS + 1 or (worksheet.max_column or 0) > MAX_COLUMNS:
            raise ValueError("worksheet exceeds row or column limit")
        # Do not trust worksheet dimensions in malformed or third-party exports.
        worksheet.reset_dimensions()
        rows = worksheet.iter_rows()
        first = next(rows, ())
        if any(getattr(cell, "data_type", None) == "f" for cell in first):
            raise ValueError("formula cells are not accepted; export values as text")
        headers = _headers([cell.value for cell in first], required)
        for index, cells in enumerate(rows, 1):
            if index > MAX_ROWS or len(cells) > MAX_COLUMNS:
                raise ValueError("worksheet exceeds row or column limit")
            if any(cell.data_type == "f" for cell in cells if hasattr(cell, "data_type")):
                raise ValueError("formula cells are not accepted; export values as text")
            values = [cell.value for cell in cells]
            if len(values) < len(headers):
                values.extend([None] * (len(headers) - len(values)))
            if len(values) > len(headers) and all(v is None for v in values[len(headers):]):
                values = values[:len(headers)]
            yield _record(headers, values)
    finally:
        workbook.close()


def read_records(path, *, phone_column="phone", email_column="email", sheet=None):
    """Yield records from a UTF-8 CSV or a selected (first by default) XLSX sheet."""
    path = Path(path)
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("input exceeds file size limit")
    required = {phone_column, email_column}
    suffix = path.suffix.lower()
    if suffix == ".csv":
        if sheet is not None:
            raise ValueError("sheet selection applies only to XLSX")
        yield from _csv_records(path, required)
    elif suffix == ".xlsx":
        yield from _xlsx_records(path, required, sheet)
    else:
        raise ValueError("only .csv and .xlsx files are supported")
