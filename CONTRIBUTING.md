# Contributing

1. Fork the repository, create a focused branch, and make your change.
2. Add a unit test demonstrating new behavior or reproducing the bug.
3. Run `python -m pip install ".[excel]"` and
   `python -m unittest discover -s tests -v`.
4. Open a pull request describing the change, test results and any limitations.

Keep lead validation conservative. Avoid guessing countries, silently changing
contact identifiers, automatic merging, or collecting data about users.

Never include real leads, phone lists, CRM exports, credentials, private company
code, or personally identifying information in examples, tests, issues or PRs.
Use synthetic test fixtures instead. Contributions are accepted under the MIT
license; only submit work you have permission to share.
