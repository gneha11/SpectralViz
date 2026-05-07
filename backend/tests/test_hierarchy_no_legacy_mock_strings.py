"""
Regression: legacy in-memory hierarchy demo labels must never reappear in source.

If this test fails, someone reintroduced demo strings. The UI showing those labels
while this test passes means a different/stale client or API process.
"""

from __future__ import annotations

from pathlib import Path

import pytest

# Exact strings from the removed mock_hierarchy() fixture — must not exist in app code.
FORBIDDEN_SUBSTRINGS = (
    "Tenant A",
    "Sensor-001",
    "sensor-meta-001",
)


def _app_py_files() -> list[Path]:
    backend_root = Path(__file__).resolve().parents[1]
    root = backend_root / "app"
    return sorted(root.rglob("*.py"))


@pytest.mark.parametrize("fragment", FORBIDDEN_SUBSTRINGS)
def test_backend_app_sources_do_not_contain_legacy_demo_labels(fragment: str) -> None:
    backend_root = Path(__file__).resolve().parents[1]
    hits: list[str] = []
    for path in _app_py_files():
        text = path.read_text(encoding="utf-8")
        if fragment in text:
            hits.append(str(path.relative_to(backend_root)))
    assert not hits, f"Forbidden demo substring {fragment!r} found in: {hits}"


def test_mock_data_module_removed() -> None:
    mock_path = Path(__file__).resolve().parents[1] / "app" / "services" / "mock_data.py"
    assert not mock_path.is_file(), "mock_data.py was removed; delete it if reintroduced accidentally"
