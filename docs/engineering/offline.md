# Local workflow for the proposed starter

From the repository root with CPython 3.12, record the interpreter patch version
and revision. No package installation, services, credentials or network are needed
for the fixture suite. Use a fresh directory. Run the same command as CI.

```sh
python3 --version
python3 -B -m unittest discover -s tests -v
```

A successful run reports a nonzero test count and OK. For targeted reruns use
`python3 -B -m unittest tests.test_contract -v`. First reproduce the failure,
check the fixture revision, and preserve the failing input. Never change the
expected answer to make the test pass. Have a peer rerun from a clean directory.

If the project already supplies approved developer tools, the equivalent test
entry is `python3 -m pytest -q`. Keep network integration checks outside
the discovered tests directory. Use behavior tests named `test_<observable>`.
Check Python with `black --check tests`, `isort --check-only tests` and
`flake8 tests`. Use Python 3.12 and 88 columns. Add reviewed versions and
hashes before enabling these tools in CI. Review pre-commit hook sources before
installation. No hook, external code scanner or service is enabled here.

The proposed Actions job fetches pinned checkout and setup actions and uses a
floating 3.12 patch on Ubuntu 24.04. Log the exact runner and interpreter for
reproduction. This is a portable check, not a byte-identical build. The job
does not trigger document sync, publish results externally or deploy services.
Review runner use and action revisions before merging.
