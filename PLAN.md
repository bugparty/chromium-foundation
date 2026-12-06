# Chromium Foundation plan

Work proceeds through independently verified gates; never prune the working source before a baseline succeeds.

1. Pin a released NaïveProxy commit, inspect build and tests, build the unmodified upstream application and run its applicable smoke tests. Record commands, host, measurements and failures.
2. Add an independent GN foundation smoke target and verify its dependency graph excludes the NaïveProxy application.
3. Add runtime, filesystem, process, JSON, HTTP/TLS/streaming and HTTP/2 tests against deterministic local fixtures; document HTTP/3 availability and security decisions.
4. Inventory downstream changes against the corresponding Chromium source, review each relevant change and validate decisions.
5. Develop staged extraction and update tooling, validate clean debug and release builds, and inventory licenses.
6. Record actual build and runtime measurements and consumption instructions.

Each successful milestone receives a separate commit. An incomplete or failing milestone remains explicitly marked in STATUS.md; success is never inferred from source presence.
