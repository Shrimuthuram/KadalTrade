"""Authentication, JWT verification, and strict RBAC tests."""

from __future__ import annotations

from conftest import invoke_api, login_demo_buyer, login_demo_merchant


def test_registration_and_login_flow():
    reg = invoke_api(
        "POST",
        "/auth/register",
        body={
            "email": "hotel.coromandel@example.com",
            "password": "StrongPassword#1",
            "role": "B2B_BUYER",
            "business_name": "Hotel Coromandel",
            "harbor": "Chennai",
            "gstin": "33AABCH9999K1Z2",
        },
    )
    assert reg["statusCode"] == 201
    assert reg["data"]["token"]
    assert reg["data"]["user"]["role"] == "B2B_BUYER"

    login = invoke_api(
        "POST",
        "/auth/login",
        body={"email": "hotel.coromandel@example.com", "password": "StrongPassword#1"},
    )
    assert login["statusCode"] == 200
    assert login["data"]["user"]["business_name"] == "Hotel Coromandel"


def test_tampered_jwt_is_rejected():
    token = login_demo_buyer()
    parts = token.split(".")
    tampered = f"{parts[0]}.{parts[1]}.invalid_signature_xyz"
    res = invoke_api("GET", "/profile", token=tampered)
    assert res["statusCode"] == 401


def test_buyer_cannot_manage_catch_lots_or_order_status():
    buyer_token = login_demo_buyer()

    res_create = invoke_api(
        "POST",
        "/catches",
        token=buyer_token,
        body={
            "species": "Fake Lot",
            "available_kg": 100,
            "rate_per_kg": 500,
            "landing_center": "Kasimedu",
            "role": "MERCHANT_ADMIN",  # attempted role spoofing in body must fail
        },
    )
    assert res_create["statusCode"] == 403

    res_update = invoke_api("PUT", "/catches/lot-vanjaram-01", token=buyer_token, body={"rate_per_kg": 100})
    assert res_update["statusCode"] == 403

    res_delete = invoke_api("DELETE", "/catches/lot-vanjaram-01", token=buyer_token)
    assert res_delete["statusCode"] == 403

    res_status = invoke_api("PUT", "/orders/ord-seed-001/status", token=buyer_token, body={"status": "DELIVERED"})
    assert res_status["statusCode"] == 403


def test_merchant_cannot_place_buyer_order():
    merchant_token = login_demo_merchant()
    res = invoke_api(
        "POST",
        "/orders",
        token=merchant_token,
        body={"catch_id": "lot-vanjaram-01", "crates": 1, "weight_kg": 20},
    )
    assert res["statusCode"] == 403


def test_buyer_cannot_read_another_buyers_order():
    reg = invoke_api(
        "POST",
        "/auth/register",
        body={
            "email": "other.buyer@example.com",
            "password": "OtherBuyer#2026",
            "role": "B2B_BUYER",
            "business_name": "Other Coastal Diner",
            "harbor": "Kochi",
        },
    )
    other_token = reg["data"]["token"]

    res_order = invoke_api("GET", "/orders/ord-seed-001", token=other_token)
    assert res_order["statusCode"] == 403

    res_challan = invoke_api("GET", "/orders/ord-seed-001/challan", token=other_token)
    assert res_challan["statusCode"] == 403
