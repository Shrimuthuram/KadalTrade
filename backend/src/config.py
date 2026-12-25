"""Configuration and structured CloudWatch logging for KadalTrade."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

TABLE_NAME = os.environ.get("TABLE_NAME", "KadalTradeData")
CHALLAN_BUCKET = os.environ.get("CHALLAN_BUCKET", "")
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")
AUTH_MODE = os.environ.get("AUTH_MODE", "jwt")  # 'cognito', 'jwt', or 'local'
DB_BACKEND = os.environ.get("DB_BACKEND", "dynamodb")  # 'dynamodb' or 'memory'
JWT_SECRET = os.environ.get("JWT_SECRET", "kadaltrade-dev-only-secret-change-in-prod")
JWT_TTL_SECONDS = int(os.environ.get("JWT_TTL_SECONDS", "43200"))
PRESIGNED_EXPIRY_SECONDS = int(os.environ.get("PRESIGNED_EXPIRY_SECONDS", "900"))
AWS_REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))

GST_RATE = "0.05"
VALID_ROLES = ("MERCHANT_ADMIN", "B2B_BUYER")
VALID_ORDER_STATUSES = ("CONFIRMED", "PACKED", "DISPATCHED", "DELIVERED", "CANCELLED")
ORDER_TRANSITIONS = {
    "CONFIRMED": ("PACKED", "CANCELLED"),
    "PACKED": ("DISPATCHED", "CANCELLED"),
    "DISPATCHED": ("DELIVERED",),
    "DELIVERED": (),
    "CANCELLED": (),
}


def now_ist() -> datetime:
    """Return the current datetime in Asia/Kolkata (IST)."""
    return datetime.now(IST)


def today_ist_str() -> str:
    """Return today's date string in YYYY-MM-DD (IST)."""
    return now_ist().strftime("%Y-%m-%d")


def now_ist_iso() -> str:
    """Return current ISO-8601 timestamp in IST."""
    return now_ist().isoformat(timespec="seconds")


def get_logger(name: str = "kadaltrade") -> logging.Logger:
    """Configure a structured JSON logger suitable for CloudWatch."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    return logger


def log_event(logger: logging.Logger, level: str, event_name: str, **fields: object) -> None:
    """Emit a structured JSON log record."""
    payload = {
        "timestamp_ist": now_ist_iso(),
        "event": event_name,
        **fields,
    }
    getattr(logger, level.lower(), logger.info)(json.dumps(payload, default=str))
