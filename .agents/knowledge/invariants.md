# Performance and architecture checks

Use [the benchmark generator](../../scripts/generate_benchmark_report.py) as the single source for numerical targets and critical limits. The [report](../../docs/benchmarks/README.md) records one run and its environment. App import timing includes Python startup. Stream throughput measures ingestion, and the retained-line cap does not bound all transient allocations.

- Recheck with `.venv/bin/python scripts/generate_benchmark_report.py --check --no-html`. A warning can pass CI. Investigate failures on comparable hardware before adjusting any threshold.
- Run `.venv/bin/python -m pytest -m tier0` for architectural and Ether import constraints. Exercise asynchronous UI transitions with headless pilots and wait for observable state instead of relying on elapsed time.
- Verify personal workflows without AI. For future institutional features, test permission narrowing, provider isolation, handling of late replies and exclusion of protected content from local storage.
- Follow the [integration and rollback checks](../../docs/developer/ROADMAP.md#integration-and-rollback) for changes to dependencies, packaging or releases. Adapter and parser tests belong in Ether.
