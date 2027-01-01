"""Fast in-process unit tests for ConfigService, KeyProfileManager, and PROVIDER_PRESETS."""

import json

import pytest

from cyguide.common.preferences import PreferencesStore
from cyguide.coordination.config_service import (
    PROVIDER_PRESETS,
    ConfigDraft,
    ConfigService,
    KeyProfileManager,
    resolve_provider_preset,
)

pytestmark = pytest.mark.fast


def test_provider_presets_resolve_known_and_unknown():
    """Known providers resolve to non-empty base_url and model; unknown returns None."""
    assert "openai" in PROVIDER_PRESETS
    assert "groq" in PROVIDER_PRESETS
    assert "anthropic" in PROVIDER_PRESETS

    openai_preset = resolve_provider_preset("OpenAI")
    assert openai_preset is not None
    assert openai_preset["base_url"] == "https://api.openai.com/v1"
    assert openai_preset["model"] == "gpt-4o"

    assert resolve_provider_preset("unknown-provider") is None


def test_key_profile_manager_lifecycle():
    """Adding, activating, and deleting profiles maintains valid active and editing pointers."""
    mgr = KeyProfileManager()
    p1 = mgr.add_key_profile(name="Primary", provider="openai", api_key="sk-111111111")
    p2 = mgr.add_key_profile(name="Backup", provider="groq", api_key="gsk-222222222")

    assert mgr.active_key_id == p1["id"]
    assert mgr.editing_profile_id == p2["id"]
    assert mgr.get_active_profile()["id"] == p1["id"]
    assert mgr.get_editing_profile()["id"] == p2["id"]

    mgr.set_active_key(p2["id"])
    assert mgr.get_active_profile()["id"] == p2["id"]

    deleted = mgr.delete_key_profile(p2["id"])
    assert deleted["id"] == p2["id"]
    assert mgr.active_key_id == p1["id"]
    assert mgr.editing_profile_id == p1["id"]

    mgr.delete_key_profile(p1["id"])
    assert mgr.cloud_keys == []
    assert mgr.active_key_id is None
    assert mgr.editing_profile_id is None


def test_config_service_load_cloud_key_state_filters_placeholders_and_resolves_active(tmp_path):
    """Loading cloud key state strips placeholder keys and selects a valid active_key_id."""
    prefs = PreferencesStore(
        data_dir=str(tmp_path),
        settings_path=str(tmp_path / "settings.json"),
        initial_settings={
            "cloud_keys": [
                {
                    "id": "k1",
                    "name": "Placeholder",
                    "provider": "openai",
                    "api_key": "sk-placeholder",
                },
                {"id": "k2", "name": "Real", "provider": "groq", "api_key": "gsk_real_key_12345"},
            ],
            "active_key_id": "missing_id",
        },
    )
    svc = ConfigService(prefs, data_dir=str(tmp_path))

    keys, active_id = svc.load_cloud_key_state()
    assert len(keys) == 2
    assert keys[0]["api_key"] == ""
    assert keys[1]["api_key"] == "gsk_real_key_12345"
    assert active_id == "k1"


def test_config_service_validate_and_normalize_collects_ordered_issues(tmp_path):
    """Invalid URLs, duplicate real keys, and invalid paths return ordered field issues."""
    prefs = PreferencesStore(db_path=":memory:", data_dir=str(tmp_path))
    svc = ConfigService(prefs, data_dir=str(tmp_path))

    bad_file = tmp_path / "not_a_dir"
    bad_file.write_text("file")

    draft = ConfigDraft(
        use_ollama=True,
        use_cloud_api=True,
        ollama_model="llama3",
        ollama_base_url="http://bad url with spaces",
        cloud_keys=[
            {"id": "k1", "name": "First", "provider": "openai", "api_key": "sk-dup-1234567890"},
            {"id": "k2", "name": "Second", "provider": "openai", "api_key": "sk-dup-1234567890"},
        ],
        active_key_id="k1",
        api_base="ftp://invalid-scheme.example.com",
        db_path=str(tmp_path / "cyguide.db"),
        exports_dir=str(bad_file),
        reports_dir="",
        tools_dir="",
    )

    normalized, issues = svc.validate_and_normalize(draft)
    assert normalized is None
    assert [i.field_id for i in issues] == [
        "cfg_ollama_base_url",
        "cfg_api_key",
        "cfg_api_base",
        "cfg_exports_dir",
    ]
    assert issues[1].profile_id == "k2"


def test_config_service_apply_and_persist_atomic_settings(tmp_path):
    """Valid draft normalizes, fills provider presets, and persists exact settings.json schema."""
    settings_path = tmp_path / "settings.json"
    prefs = PreferencesStore(data_dir=str(tmp_path), settings_path=str(settings_path))
    svc = ConfigService(prefs, data_dir=str(tmp_path))

    draft = ConfigDraft(
        use_ollama=True,
        use_cloud_api=False,
        ollama_model="  mistral  ",
        ollama_base_url="localhost:11434///",
        cloud_keys=[
            {
                "id": "k1",
                "name": "Groq",
                "provider": "groq",
                "api_key": "gsk_valid_key_12345",
                "model": "",
                "base_url": "",
                "enabled": True,
            }
        ],
        active_key_id="k1",
        api_base="",
        db_path="",
        exports_dir=str(tmp_path / "exports"),
        reports_dir=str(tmp_path / "reports"),
        tools_dir="",
    )

    normalized, issues = svc.validate_and_normalize(draft)
    assert issues == []
    assert normalized is not None
    assert normalized.ollama_model == "mistral"
    assert normalized.ollama_base_url == "http://localhost:11434"
    assert normalized.api_base == "https://api.groq.com/openai/v1"
    assert normalized.api_model == "llama-3.3-70b-versatile"

    updates = svc.apply_config(normalized)
    assert updates["use_ollama"] is True
    assert updates["use_cloud_api"] is False
    assert updates["active_key_id"] == "k1"

    persisted = json.loads(settings_path.read_text(encoding="utf-8"))
    assert persisted["ollama_model"] == "mistral"
    assert persisted["ollama_base_url"] == "http://localhost:11434"
    assert persisted["api_key"] == "gsk_valid_key_12345"
    assert persisted["api_type"] == "groq"
    assert persisted["exports_dir"] == str(tmp_path / "exports")
    assert persisted["reports_dir"] == str(tmp_path / "reports")


def test_config_service_reset_to_defaults_preserves_cloud_keys(tmp_path):
    """Resetting defaults restores standard settings while preserving saved cloud_keys."""
    settings_path = tmp_path / "settings.json"
    prefs = PreferencesStore(
        data_dir=str(tmp_path),
        settings_path=str(settings_path),
        initial_settings={
            "use_ollama": True,
            "use_cloud_api": False,
            "ollama_model": "codellama",
            "cloud_keys": [
                {
                    "id": "k1",
                    "name": "Saved",
                    "provider": "openai",
                    "api_key": "sk-keep-me",
                    "model": "custom-model",
                    "base_url": "https://custom.endpoint/v1",
                }
            ],
            "active_key_id": "k1",
            "tools_dir": str(tmp_path),
        },
    )
    svc = ConfigService(prefs, data_dir=str(tmp_path))

    defaults = svc.reset_to_defaults(persist=True)
    assert defaults["use_ollama"] is False
    assert defaults["use_cloud_api"] is True
    assert defaults["ollama_model"] == "gemma"
    assert defaults["tools_dir"] is None
    assert defaults["cloud_keys"][0]["api_key"] == "sk-keep-me"
    assert defaults["active_key_id"] == "k1"

    persisted = json.loads(settings_path.read_text(encoding="utf-8"))
    assert persisted["use_ollama"] is False
    assert persisted["cloud_keys"][0]["api_key"] == "sk-keep-me"


def test_config_service_switch_active_key_and_toggles(tmp_path):
    """switch_active_key, toggle_ollama, and toggle_cloud_api persist state atomically."""
    settings_path = tmp_path / "settings.json"
    prefs = PreferencesStore(
        data_dir=str(tmp_path),
        settings_path=str(settings_path),
        initial_settings={
            "use_ollama": False,
            "use_cloud_api": True,
            "cloud_keys": [
                {"id": "k1", "name": "Key 1", "provider": "openai", "api_key": "sk-1"},
                {"id": "k2", "name": "Key 2", "provider": "groq", "api_key": "gsk-2"},
            ],
            "active_key_id": "k1",
        },
    )
    svc = ConfigService(prefs, data_dir=str(tmp_path))

    activated = svc.switch_active_key("k2")
    assert activated is not None
    assert activated["name"] == "Key 2"
    assert prefs.get("active_key_id") == "k2"
    assert svc.switch_active_key("nonexistent") is None

    assert svc.toggle_ollama() is True
    assert prefs.get("use_ollama") is True

    assert svc.toggle_cloud_api() is False
    assert prefs.get("use_cloud_api") is False
