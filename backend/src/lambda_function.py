"""AWS Lambda entrypoint for KadalTrade API and scheduled EOD reconciliation."""

from __future__ import annotations

from typing import Any, Dict

from config import get_logger, log_event
from db import get_store
from handlers import handle_reconcile, route_request

logger = get_logger("kadaltrade.lambda")


def lambda_handler(event: Dict[str, Any], context: Any = None) -> Dict[str, Any]:
    """Handle API Gateway REST events, Lambda Function URL HTTP events, and EventBridge schedules."""
    if event.get("source") == "aws.events" or event.get("detail-type") == "Scheduled Event":
        log_event(logger, "info", "eventbridge_reconciliation_triggered")
        return handle_reconcile(get_store())

    return route_request(event)
