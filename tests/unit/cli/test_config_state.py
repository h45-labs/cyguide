import pytest

hypothesis = pytest.importorskip("hypothesis")
from hypothesis import given  # noqa: E402
from hypothesis import strategies as st  # noqa: E402

from cyguide.coordination.config_service import KeyProfileManager

pytestmark = pytest.mark.fast


@given(
    st.lists(
        st.text(min_size=10, max_size=50, alphabet="abcdefghijklmnopqrstuvwxyz0123456789-_"),
        min_size=1,
        max_size=10,
        unique=True,
    )
)
def test_key_uniqueness_validation_invariant(keys):
    """Property: Real API keys are rejected if duplicated, while placeholders are exempt."""
    from cyguide.pedagogy.explainer import is_placeholder_key

    real_keys = [k for k in keys if not is_placeholder_key(k)]
    if not real_keys:
        return

    mgr = KeyProfileManager()
    for i, k in enumerate(real_keys):
        mgr.add_key_profile(name=f"Key {i}", api_key=k)

    # All inserted real keys must be detected as non-unique when tested against other IDs
    for k in real_keys:
        assert mgr.validate_key_uniqueness(k, exclude_id="non_existent") is False
        # But valid when excluding the profile that owns it
        owner = next(p for p in mgr.cloud_keys if p["api_key"] == k)
        assert mgr.validate_key_uniqueness(k, exclude_id=owner["id"]) is True

    # Placeholders are exempt from duplicate collisions
    assert mgr.validate_key_uniqueness("sk-placeholder") is True
    assert mgr.validate_key_uniqueness("") is True

    # A fresh unique key must pass
    assert mgr.validate_key_uniqueness("sk-brand-new-completely-unique-key-12345") is True
