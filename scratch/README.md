# Historical diagnostics

Run the maintained regression suite from the repository root with `python -m pytest`.
The scripts in this directory predate device pairing and the ordered input protocol.
Several expect a shared token, a separate root navigation engine, or timing debounce.
Use the tests in `tests/` for those behaviors. The old exploratory scripts remain for
reference and may require an older checkout to run.
