"""Console logging helpers with an optional structured JSON representation."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any


class JsonFormatter(logging.Formatter):
    """Format stable log fields as one JSON object per line."""

    _reserved = frozenset(logging.makeLogRecord({}).__dict__)

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in self._reserved and key not in {"message", "asctime"}:
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False, sort_keys=True)


def configure_logging(level: str = "INFO", *, json_logs: bool = False) -> logging.Logger:
    """Configure the package logger idempotently without creating log files."""

    logger = logging.getLogger("synthfinance")
    logger.setLevel(level.upper())
    logger.propagate = False
    logger.handlers.clear()

    handler = logging.StreamHandler()
    handler.setLevel(level.upper())
    if json_logs:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S%z",
            )
        )
    logger.addHandler(handler)
    return logger
