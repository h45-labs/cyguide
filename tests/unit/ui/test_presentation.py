"""Fast unit tests for cyguide.ui.presentation schema ordering and formatting helpers."""

import pytest

from cyguide.ui.presentation import SCHEMA_CANONICAL_ORDER, get_schema_sort_key

pytestmark = pytest.mark.fast


def test_schema_canonical_order_places_infrastructure_before_findings():
    assert SCHEMA_CANONICAL_ORDER.index("network.host") < SCHEMA_CANONICAL_ORDER.index(
        "network.service"
    )
    assert SCHEMA_CANONICAL_ORDER.index("network.service") < SCHEMA_CANONICAL_ORDER.index(
        "vulnerability.found"
    )


def test_get_schema_sort_key_orders_known_then_unknown_alphabetically():
    schemas = [
        "custom.zeta",
        "vulnerability.found",
        "custom.alpha",
        "network.host",
        "network.service",
    ]
    assert sorted(schemas, key=get_schema_sort_key) == [
        "network.host",
        "network.service",
        "vulnerability.found",
        "custom.alpha",
        "custom.zeta",
    ]


def test_format_activity():
    """Verify that format_activity formats different schemas and event types correctly."""
    import json

    from cyguide.ui.presentation import format_activity_entry as format_activity

    # 1. System event (Ran nmap)
    line = format_activity("Session 22:40:20", "system.event", "Ran nmap")
    assert line == "[22:40:20] Run: nmap"

    # 2. network.host
    host_json = json.dumps({"pik": {"ip": "192.168.1.1"}, "data": {}})
    line = format_activity(
        "Session 22:40:20", "network.host", "Discovered network.host", finding_json=host_json
    )
    assert line == "[22:40:20] Host: 192.168.1.1"

    # 3. network.service
    service_json = json.dumps({"pik": {"port": 80}, "data": {"service_name": "http"}})
    line = format_activity(
        "Session 22:40:20",
        "network.service",
        "Discovered network.service",
        finding_json=service_json,
    )
    assert line == "[22:40:20] Port: 80 (http)"

    # 4. dns.record
    dns_json = json.dumps({"pik": {"domain": "api.example.com"}})
    line = format_activity(
        "Session 22:40:20", "dns.record", "Discovered dns.record", finding_json=dns_json
    )
    assert line == "[22:40:20] Domain: api.example.com"

    # 5. web.endpoint
    web_json = json.dumps({"pik": {"url": "https://example.com/admin"}})
    line = format_activity(
        "Session 22:40:20", "web.endpoint", "Discovered web.endpoint", finding_json=web_json
    )
    assert line == "[22:40:20] URL: example.com/admin"

    # 6. network.netblock
    net_json = json.dumps({"pik": {"cidr": "10.0.0.0/24"}})
    line = format_activity(
        "MyLongSessionName",
        "network.netblock",
        "Discovered network.netblock",
        finding_json=net_json,
    )
    assert line == "[MyLongSe..] Netblock: 10.0.0.0/24"
