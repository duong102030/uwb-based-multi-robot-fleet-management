"""Require one explicit test level so marker selection cannot omit new tests silently."""

import pytest


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Reject missing or ambiguous unit/integration classification at collection.

    Args:
        items: Collected Python tests, before marker-based deselection.

    Raises:
        pytest.UsageError: If a test has zero or multiple level markers.
    """
    for item in items:
        test_levels = [
            level for level in ("unit", "integration")
            if item.get_closest_marker(level) is not None
        ]
        if len(test_levels) != 1:
            raise pytest.UsageError(
                f"{item.nodeid}: declare exactly one of unit or integration"
            )
