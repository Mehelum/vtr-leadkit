"""Local-first lead data quality utilities."""

from .audit import audit_records, normalize_phone, normalize_email
from .importers import read_records

__all__ = ["audit_records", "normalize_phone", "normalize_email", "read_records"]
__version__ = "0.1.0"
