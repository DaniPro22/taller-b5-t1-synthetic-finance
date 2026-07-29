"""Logging remains console-only and supports structured output."""

from __future__ import annotations

import json
import logging

from synthfinance.logging_utils import JsonFormatter, configure_logging


def test_configure_logging_is_idempotent() -> None:
    first = configure_logging("INFO")
    second = configure_logging("DEBUG")

    assert first is second
    assert second.level == logging.DEBUG
    assert len(second.handlers) == 1


def test_json_formatter_contains_common_fields() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="synthfinance.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello",
        args=(),
        exc_info=None,
    )

    payload = json.loads(formatter.format(record))
    assert payload["level"] == "INFO"
    assert payload["logger"] == "synthfinance.test"
    assert payload["message"] == "hello"
