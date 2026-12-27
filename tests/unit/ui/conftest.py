"""Synthetic catalog for headless browser and lesson tests."""

from types import SimpleNamespace

import pytest


@pytest.fixture
def lesson_catalog(monkeypatch):
    # Deliberately unsorted so the browser must apply curriculum ordering.
    groups = {
        "Web Enumeration": ["http_probe", "ffuf", "gobuster"],
        "Vulnerability Assessment": ["sqlmap", "nuclei", "searchsploit", "nikto"],
        "Network Reconnaissance": ["netexec", "dnspython", "subfinder", "whois", "nmap"],
    }
    lessons = {
        "nmap": ("RFC 793", [["-sV"], ["-Pn"], [], [], [], [], []]),
        "whois": ("RFC 3912", [[], [], []]),
        "nuclei": ("Template overview", [[], [], [], [], []]),
    }
    entries = {}
    for category, names in groups.items():
        for name in names:
            meta = SimpleNamespace(
                name=name,
                binary=name,
                category=category,
                description="",
                one_line_summary=f"Example {name}",
                theory="",
            )
            manifest = SimpleNamespace(meta=meta, input={}, output={})
            if name in lessons:
                meta.theory, flag_sets = lessons[name]
                manifest.learning = SimpleNamespace(
                    flags=[],
                    recipes=[
                        SimpleNamespace(name=f"Lesson {i}", description="Example", flags=flags)
                        for i, flags in enumerate(flag_sets, 1)
                    ],
                )
            entries[name] = {"manifest": manifest}

    registry = SimpleNamespace(
        list_tools=lambda: list(entries),
        get_tool=entries.get,
        get_tool_summary=lambda name, include_profiles: {"binary": name, "installed": False},
    )
    monkeypatch.setattr("cyguide.app.load_registry", lambda tools_dir: registry)
