"""Pruebas unitarias para el orquestador CLI (flows.job)."""
from __future__ import annotations

from flows import job


def test_stages_registry_contains_expected_order():
    assert list(job.STAGES) == ["ingestion", "silver", "gold", "train"]
