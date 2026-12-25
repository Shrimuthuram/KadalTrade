"""S3 Delivery Challan PDF generation, Presigned URLs, CSV ledger, analytics, and assistant tests."""

from __future__ import annotations

import os
from unittest.mock import MagicMock

from conftest import invoke_api, login_demo_buyer, login_demo_merchant
from pdf_challan import build_gst_challan_pdf, store_challan_and_get_url


def test_pure_python_pdf_generation_and_s3_presigned_url(monkeypatch):
    buyer_token = login_demo_buyer()
    order_res = invoke_api("GET", "/orders/ord-seed-001", token=buyer_token)
    assert order_res["statusCode"] == 200
    order = order_res["data"]["order"]

    pdf_bytes = build_gst_challan_pdf(order)
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert b"KADALTRADE WHOLESALE SEAFOOD PORTAL" in pdf_bytes
    assert b"33AABCK1234F1Z5" in pdf_bytes
    assert b"xref" in pdf_bytes
    assert pdf_bytes.strip().endswith(b"%%EOF")

    # Verify S3 upload & 15-minute Presigned URL call using mock boto3 S3 client
    mock_s3 = MagicMock()
    mock_s3.generate_presigned_url.return_value = "https://s3.amazonaws.com/kadaltrade-challans-test/challan.pdf?X-Amz-Expires=900"
    monkeypatch.setenv("CHALLAN_BUCKET", "kadaltrade-challans-test")

    url_res = store_challan_and_get_url(order, s3_client=mock_s3)
    assert url_res["storage_mode"] == "s3_presigned"
    assert url_res["expires_in_seconds"] == 900
    assert "X-Amz-Expires=900" in url_res["presigned_url"]
    mock_s3.put_object.assert_called_once()
    mock_s3.generate_presigned_url.assert_called_once()


def test_challan_endpoint_analytics_export_notifications_and_assistant():
    merchant_token = login_demo_merchant()
    buyer_token = login_demo_buyer()

    challan = invoke_api("GET", "/orders/ord-seed-001/challan", token=buyer_token)
    assert challan["statusCode"] == 200
    assert challan["data"]["content_type"] == "application/pdf"

    dash_m = invoke_api("GET", "/dashboard/summary", token=merchant_token)
    assert dash_m["statusCode"] == 200
    assert dash_m["data"]["kpis"]["active_lots"] >= 6

    analytics = invoke_api("GET", "/analytics/market", token=merchant_token)
    assert analytics["statusCode"] == 200
    assert len(analytics["data"]["species_demand"]) >= 6

    csv_export = invoke_api("GET", "/reports/export", token=merchant_token)
    assert csv_export["statusCode"] == 200
    assert csv_export["data"]["filename"].endswith(".csv")

    notifs = invoke_api("GET", "/notifications", token=buyer_token)
    assert notifs["statusCode"] == 200
    assert notifs["data"]["unread_count"] >= 1
    nid = notifs["data"]["items"][0]["notification_id"]
    mark = invoke_api("PUT", f"/notifications/{nid}/read", token=buyer_token)
    assert mark["statusCode"] == 200
    assert mark["data"]["item"]["read"] is True

    assistant = invoke_api(
        "POST",
        "/assistant/query",
        token=merchant_token,
        body={"question": "What is today's morning revenue and top selling species?"},
    )
    assert assistant["statusCode"] == 200
    assert "INR" in assistant["data"]["answer"]

    reconcile = invoke_api("POST", "/reconcile", token=merchant_token, body={})
    assert reconcile["statusCode"] == 200
    assert reconcile["data"]["closed_lots"] >= 1
