"""Financial Decimal math, order lifecycle transitions, and cancellation stock rollback tests."""

from __future__ import annotations

from decimal import Decimal

from conftest import invoke_api, login_demo_buyer, login_demo_merchant
from pricing import calculate_order_totals


def test_exact_inr_decimal_math():
    totals = calculate_order_totals(
        weight_kg="20",
        rate_per_kg="890",
        crates=1,
        ice_charge_per_crate="85",
        crate_deposit_per_crate="250",
    )
    # 20 * 890 = 17800; + 85 + 250 = 18135 subtotal; 5% GST = 906.75; total = 19041.75
    assert totals["net_fish_cost"] == Decimal("17800.00")
    assert totals["ice_charge"] == Decimal("85.00")
    assert totals["crate_deposit"] == Decimal("250.00")
    assert totals["subtotal"] == Decimal("18135.00")
    assert totals["gst_amount"] == Decimal("906.75")
    assert totals["grand_total"] == Decimal("19041.75")
    assert totals["grand_total_paise"] == 1904175


def test_order_lifecycle_and_cancellation_stock_rollback():
    merchant_token = login_demo_merchant()
    buyer_token = login_demo_buyer()

    # Check initial stock of lot-vanjaram-01 (135 kg)
    before = invoke_api("GET", "/catches/lot-vanjaram-01")
    assert before["data"]["item"]["available_kg"] == 135

    # Place order for 20 kg (1 crate)
    order_res = invoke_api(
        "POST",
        "/orders",
        token=buyer_token,
        body={"catch_id": "lot-vanjaram-01", "crates": 1, "weight_kg": 20},
    )
    assert order_res["statusCode"] == 201
    order = order_res["data"]["order"]
    assert order["status"] == "CONFIRMED"
    assert order["grand_total"] == 19041.75
    assert order_res["data"]["remaining_kg"] == 115

    # Progress CONFIRMED -> PACKED -> DISPATCHED -> DELIVERED
    for next_status in ("PACKED", "DISPATCHED", "DELIVERED"):
        upd = invoke_api(
            "PUT",
            f"/orders/{order['order_id']}/status",
            token=merchant_token,
            body={"status": next_status},
        )
        assert upd["statusCode"] == 200
        assert upd["data"]["order"]["status"] == next_status

    # Cannot cancel a DELIVERED order
    bad_cancel = invoke_api(
        "PUT",
        f"/orders/{order['order_id']}/status",
        token=merchant_token,
        body={"status": "CANCELLED"},
    )
    assert bad_cancel["statusCode"] == 409

    # Place another order and cancel it -> stock must restore atomically
    order2_res = invoke_api(
        "POST",
        "/orders",
        token=buyer_token,
        body={"catch_id": "lot-vanjaram-01", "crates": 1, "weight_kg": 15},
    )
    assert order2_res["statusCode"] == 201
    assert order2_res["data"]["remaining_kg"] == 100
    oid2 = order2_res["data"]["order"]["order_id"]

    cancel_res = invoke_api(
        "PUT",
        f"/orders/{oid2}/status",
        token=merchant_token,
        body={"status": "CANCELLED"},
    )
    assert cancel_res["statusCode"] == 200
    assert cancel_res["data"]["order"]["status"] == "CANCELLED"

    after = invoke_api("GET", "/catches/lot-vanjaram-01")
    assert after["data"]["item"]["available_kg"] == 115
