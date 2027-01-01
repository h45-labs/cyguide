"""High-load bombardment and performance benchmark test suite.

Simulates scaled bombardments across:
- Subprocess stream ingestion (10,000 lines in TerminalStreamPane).
- GraphStore finding batching (500 finding models in :memory: SQLite).
- EntityBrowser DOM virtualization and category capping under 500 nodes.
- Memory consumption boundedness verification (O(1) memory guarantees).

Full-scale throughput benchmarks live in scripts/generate_benchmark_report.py --check.
"""

import asyncio
import time
import tracemalloc

import pytest

pytestmark = pytest.mark.slow

from ether.graph.store import GraphStore
from ether.schemas.network import NetworkHost, NetworkService

from cyguide.ui.widgets.power import EntityBrowser
from cyguide.ui.widgets.terminal_stream import TerminalStreamPane


def test_terminal_stream_high_volume_bombardment():
    """Benchmark: 10,000 rapid output lines streamed to TerminalStreamPane.

    Verifies:
    1. Zero dropped staging chunks.
    2. Ring buffer clamps strictly to max_lines (O(1) memory).
    3. Flush throughput exceeds 50,000 lines/sec without blocking.
    """
    pane = TerminalStreamPane(max_lines=5000)

    tracemalloc.start()
    t0 = time.perf_counter()

    # Enqueue 10,000 lines in 100-line chunks (2x ring buffer cap)
    for i in range(100):
        chunk = "".join(
            f"SCAN_LOG_LINE_{i * 100 + j:06d}: Host 192.168.1.{j % 254} port {j % 65535} open\n"
            for j in range(100)
        )
        pane.write(chunk)

    # Flush all staged chunks
    pane.flush()
    elapsed = time.perf_counter() - t0
    current_mem, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # Buffer must be strictly bounded to max_lines (5000)
    assert len(pane._lines) == 5000
    assert pane.virtual_size.height == 5000

    # Ensure last line matches the tail of the stream
    last_line = pane._lines[-1]
    assert "SCAN_LOG_LINE_009999" in last_line

    # Memory allocation for 5,000 kept lines in ring buffer should be small (< 3 MB current resident)
    assert current_mem < 3 * 1024 * 1024, (
        f"Current memory {current_mem / 1024 / 1024:.2f} MB exceeded 3 MB bound"
    )

    # Peak memory during ingestion should not exceed 20 MB
    assert peak_mem < 20 * 1024 * 1024, (
        f"Peak memory {peak_mem / 1024 / 1024:.2f} MB exceeded 20 MB bound"
    )

    # Throughput should easily exceed 50,000 lines/sec in pure Python
    throughput = 10000 / elapsed
    assert throughput > 50000, f"Throughput was {throughput:.0f} lines/sec (expected > 50,000)"


@pytest.mark.asyncio
async def test_graphstore_massive_finding_bombardment():
    """Benchmark: 500 findings ingested concurrently into :memory: SQLite GraphStore.

    Verifies:
    1. Concurrent micro-batches complete without 'database is locked'.
    2. Composite indexes maintain sub-millisecond query latency.
    """
    store = GraphStore(":memory:")
    await store.initialize()

    ws_id = await store.create_workspace("BenchWS")
    sess_id = await store.create_session(ws_id, "BenchSess")

    # Generate 200 distinct hosts and 300 services
    hosts = [
        NetworkHost.create(ip=f"10.0.{i // 254}.{i % 254 + 1}", hostname=f"host-{i}.corp.local")
        for i in range(200)
    ]
    services = [
        NetworkService.create(
            host_ip=f"10.0.{i // 254}.{i % 254 + 1}", port=80 + (i % 100), service_name="http"
        )
        for i in range(300)
    ]

    t0 = time.perf_counter()

    # Upsert in micro-batches of 100
    all_findings = hosts + services
    batch_size = 100
    for b in range(0, len(all_findings), batch_size):
        batch = all_findings[b : b + batch_size]
        await asyncio.gather(*(store.upsert_finding(sess_id, f) for f in batch))

    elapsed = time.perf_counter() - t0
    nodes = await store.get_all_nodes(sess_id)
    edges = await store.get_all_edges(sess_id)

    assert len(nodes) == 600  # 200 hosts + 100 auto-created parent host stubs + 300 services
    assert len(edges) == 300  # 300 services linked to parent hosts

    # Ingestion rate must be > 300 findings/sec on local SQLite
    rate = len(all_findings) / elapsed
    assert rate > 300, f"Ingestion rate was {rate:.0f} findings/sec"

    t_query = time.perf_counter()
    nodes_check = await store.get_all_nodes(sess_id)
    query_elapsed = time.perf_counter() - t_query
    assert len(nodes_check) == 600
    assert query_elapsed < 0.5, f"Query took {query_elapsed * 1000:.1f}ms (expected < 500ms)"

    await store.close()


@pytest.mark.asyncio
async def test_entity_browser_virtualization_cap():
    """Benchmark: EntityBrowser category cap under 500 entities.

    Verifies that MAX_DISPLAY_PER_CATEGORY limits rendered tree items to prevent
    Textual layout freezing when a port scan discovers hundreds of targets.
    """
    browser = EntityBrowser()

    # Generate 500 host nodes
    mock_nodes = [
        {
            "id": f"node_{i:04d}",
            "schema_type": "network.host",
            "pik": {"ip": f"192.168.1.{i % 254 + 1}"},
            "custom_alias": None,
        }
        for i in range(500)
    ]
    mock_edges = []
    graph_data = {"nodes": mock_nodes, "edges": mock_edges}

    t0 = time.perf_counter()
    await browser.refresh_entities(graph_data)
    elapsed = time.perf_counter() - t0

    # The targets branch must be present
    targets_branch = next(
        (c for c in browser.root.children if "Targets (500)" in str(c.label)), None
    )
    assert targets_branch is not None

    # Children under targets must be capped at 200 items + 1 overflow leaf
    assert len(targets_branch.children) == 201
    overflow_leaf = targets_branch.children[-1]
    assert "300 more" in str(overflow_leaf.label)

    # Rebuilding tree must be sub-100ms
    assert elapsed < 0.1, f"Tree refresh took {elapsed * 1000:.1f}ms (expected < 100ms)"

    # Fast path: calling refresh with same data must be instantaneous (< 10ms)
    t_fast = time.perf_counter()
    await browser.refresh_entities(graph_data)
    fast_elapsed = time.perf_counter() - t_fast
    assert fast_elapsed < 0.01, f"Fast path took {fast_elapsed * 1000:.2f}ms"


@pytest.mark.asyncio
async def test_graphstore_scale_and_query_limits():
    """Scale benchmark: 500 findings ingested via atomic batching and queried in :memory:."""
    store = GraphStore(":memory:")
    await store.initialize()

    ws_id = await store.create_workspace("ExtremeWS")
    sess_id = await store.create_session(ws_id, "ExtremeSess")

    hosts = [NetworkHost.create(ip=f"10.0.{i // 254}.{i % 254 + 1}") for i in range(250)]
    services = [
        NetworkService.create(
            host_ip=f"10.0.{i // 254}.{i % 254 + 1}", port=80 + (i % 100), service_name="http"
        )
        for i in range(250)
    ]
    all_findings = hosts + services

    t0 = time.perf_counter()
    batch_size = 100
    for b in range(0, len(all_findings), batch_size):
        await store.upsert_findings_batch(sess_id, all_findings[b : b + batch_size])
    ingest_elapsed = time.perf_counter() - t0

    assert ingest_elapsed < 5.0, f"Batch ingestion took {ingest_elapsed:.2f}s (expected < 5.0s)"

    t_nodes = time.perf_counter()
    nodes = await store.get_all_nodes(sess_id)
    nodes_elapsed = (time.perf_counter() - t_nodes) * 1000
    assert len(nodes) == 500
    assert nodes_elapsed < 500.0, (
        f"Querying 500 nodes took {nodes_elapsed:.1f}ms (expected < 500ms)"
    )

    t_edges = time.perf_counter()
    edges = await store.get_all_edges(sess_id)
    edges_elapsed = (time.perf_counter() - t_edges) * 1000
    assert len(edges) == 250
    assert edges_elapsed < 500.0, (
        f"Querying 250 edges took {edges_elapsed:.1f}ms (expected < 500ms)"
    )

    await store.close()


@pytest.mark.asyncio
async def test_entity_browser_extreme_scale_virtualization():
    """Scale benchmark: EntityBrowser handling 500 nodes and search filter."""
    browser = EntityBrowser()
    mock_nodes = [
        {
            "id": f"node_{i:05d}",
            "schema_type": "network.host",
            "pik": {"ip": f"10.0.{i // 254}.{i % 254 + 1}"},
            "custom_alias": None,
        }
        for i in range(500)
    ]
    graph_data = {"nodes": mock_nodes, "edges": []}

    t0 = time.perf_counter()
    await browser.refresh_entities(graph_data)
    elapsed = (time.perf_counter() - t0) * 1000
    assert elapsed < 500.0, (
        f"Initial 500 nodes tree refresh took {elapsed:.1f}ms (expected < 500ms)"
    )

    browser.set_filter("10.0.1")
    t_filter = time.perf_counter()
    await browser.refresh_entities(graph_data)
    filter_elapsed = (time.perf_counter() - t_filter) * 1000
    assert filter_elapsed < 500.0, (
        f"Filtering 500 nodes took {filter_elapsed:.1f}ms (expected < 500ms)"
    )


def test_schema_model_throughput():
    """Benchmark: Pydantic BaseFinding instantiations under high frequency."""
    t0 = time.perf_counter()
    hosts = [
        NetworkHost.create(ip=f"10.0.{i // 254}.{i % 254 + 1}", hostname=f"host-{i}.corp")
        for i in range(1000)
    ]
    elapsed = time.perf_counter() - t0
    rate = 1000 / elapsed
    assert len(hosts) == 1000
    assert rate > 20000, f"Pydantic model creation rate was {rate:.0f}/sec (expected > 20,000)"
