# Security and privacy

This is an early-stage local command-line tool, not a security-reviewed import service.
Use only trusted local CSV/XLSX files, install supported dependency versions, and
avoid processing submissions from untrusted parties without additional isolation.

Reports omit contact values by default. If you explicitly request normalized
values, treat the result as sensitive data. Do not commit it or upload it to
public issue trackers. Output redaction does not protect the original input file.

For vulnerability reports, use GitHub private vulnerability reporting if
enabled. Otherwise open a minimal issue requesting a private reporting channel;
do not include exploit details, credentials, or personal data in a public issue.
