"""Copilot Studio Agents — live dataset queries (default filters)."""

from __future__ import annotations

import pytest

from ._live import assert_dataset_ok, page_datasets, pytestmark_live

PAGE = "Copilot Studio Agents"
pytestmark = pytestmark_live


@pytest.mark.parametrize("dataset", page_datasets(PAGE))
def test_copilot_studio_agents_dataset(warehouse, dataset):
    result = assert_dataset_ok(warehouse, PAGE, dataset)
    assert result.rows, f"{dataset} returned no rows"
