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
