from __future__ import annotations

import json
from pathlib import Path

import pytest


def test_source_type_registry_contains_task1_source_types():
    path = Path("configs/source_type_registry.json")

    if not path.exists():
        pytest.skip("Source type registry not created yet.")

    registry = json.loads(path.read_text(encoding="utf-8"))

    expected = {
        "legal_document",
        "legal_news",
        "standard",
        "technical_regulation",
        "legal_qna",
        "legal_consulting",
    }

    assert expected.issubset(set(registry.keys()))


def test_each_registry_entry_has_required_sections():
    path = Path("configs/source_type_registry.json")

    if not path.exists():
        pytest.skip("Source type registry not created yet.")

    registry = json.loads(path.read_text(encoding="utf-8"))

    for source_type, spec in registry.items():
        assert spec.get("vietnamese_name"), source_type
        assert spec.get("task1_mapping"), source_type
        assert isinstance(spec.get("required_common_fields"), list), source_type
        assert isinstance(spec.get("required_source_fields"), list), source_type
