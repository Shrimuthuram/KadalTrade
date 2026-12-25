"""Shared pytest fixtures for KadalTrade backend test suite."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import pytest

SRC_DIR = str(Path(__file__).resolve().parents[1] / "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

os.environ["DB_BACKEND"] = "memory"
os.environ["AUTH_MODE"] = "jwt"
os.environ["CHALLAN_BUCKET"] = ""

from db import get_store  # noqa: E402
from lambda_function import lambda_handler  # noqa: E402
from seed import seed_initial_data  # noqa: E402


@pytest.fixture(autouse=True)
def reset_store():
    store = get_store()
    store.clear()
    seed_initial_data(store)
    yield store


def invoke_api(
    method: str,
    path: str,
    *,
    body: Optional[Dict[str, Any]] = None,
    token: Optional[str] = None,
    query: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    headers: Dict[str, str] = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    event = {
        "httpMethod": method,
        "path": path,
        "headers": headers,
        "queryStringParameters": query or {},
        "body": json.dumps(body) if body is not None else None,
    }
    res = lambda_handler(event, None)
    return {
        "statusCode": res["statusCode"],
        "headers": res.get("headers", {}),
        "data": json.loads(res["body"]) if res.get("body") else {},
    }


def login_demo_merchant() -> str:
    res = invoke_api("POST", "/auth/login", body={"email": "merchant@kadaltrade.in", "password": "KadalMerchant#2026"})
    assert res["statusCode"] == 200
    return res["data"]["token"]


def login_demo_buyer() -> str:
    res = invoke_api("POST", "/auth/login", body={"email": "buyer@marinahotel.in", "password": "KadalBuyer#2026"})
    assert res["statusCode"] == 200
    return res["data"]["token"]
