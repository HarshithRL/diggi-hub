"""HR Filtered · Detail — live dataset queries (default filters)."""

from __future__ import annotations

import pytest

from ._live import assert_dataset_ok, page_datasets, pytestmark_live

PAGE = "HR Filtered · Detail"
pytestmark = pytestmark_live


@pytest.mark.parametrize("dataset", page_datasets(PAGE))
def test_hr_detail_dataset(warehouse, dataset):
    result = assert_dataset_ok(warehouse, PAGE, dataset)
    assert result.rows, f"{dataset} returned no rows"
