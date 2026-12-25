"""Multi-threaded concurrency stress test for atomic catch stock reservation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from conftest import invoke_api, login_demo_buyer, login_demo_merchant


def test_concurrent_buyers_racing_for_last_20kg():
    merchant_token = login_demo_merchant()
    buyer_token = login_demo_buyer()

    # Merchant publishes a scarce 20 kg Vanjaram lot
    create = invoke_api(
        "POST",
        "/catches",
        token=merchant_token,
        body={
            "species": "Vanjaram / Seer Fish",
            "grade": "Export Grade",
            "available_kg": 20,
            "rate_per_kg": 920,
            "landing_center": "Kasimedu Fishing Harbour",
            "crate_weight_kg": 20,
        },
    )
    assert create["statusCode"] == 201
    scarce_catch_id = create["data"]["item"]["catch_id"]

    def attempt_buy(_idx: int) -> int:
        res = invoke_api(
            "POST",
            "/orders",
            token=buyer_token,
            body={"catch_id": scarce_catch_id, "crates": 1, "weight_kg": 20},
        )
        return res["statusCode"]

    # Launch 10 simultaneous buyer requests for the final 20 kg
    with ThreadPoolExecutor(max_workers=10) as pool:
        statuses = list(pool.map(attempt_buy, range(10)))

    assert statuses.count(201) == 1
    assert statuses.count(409) == 9

    final_lot = invoke_api("GET", f"/catches/{scarce_catch_id}")
    assert final_lot["statusCode"] == 200
    assert final_lot["data"]["item"]["available_kg"] == 0
    assert final_lot["data"]["item"]["sold_kg"] == 20
