"""Idempotent seed data loader for KadalTrade live Morning Catch Board."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List

from auth import hash_password
from config import now_ist_iso, today_ist_str


DEMO_MERCHANT_ID = "merchant-kasimedu-01"
DEMO_BUYER_ID = "buyer-marinabay-01"


def seed_initial_data(store: Any, market_date: str | None = None) -> Dict[str, Any]:
    """Seed realistic coastal morning catch lots, demo Merchant/Buyer profiles, and welcome notifications."""
    date_str = market_date or today_ist_str()
    ts = now_ist_iso()

    # 1. Seed demo Merchant & Buyer accounts (idempotent)
    merchant_email = "merchant@kadaltrade.in"
    if not store.get_item(f"EMAIL#{merchant_email}", "USER"):
        pw_hash, salt = hash_password("KadalMerchant#2026")
        store.put_item(
            {
                "PK": f"EMAIL#{merchant_email}",
                "SK": "USER",
                "user_id": DEMO_MERCHANT_ID,
                "email": merchant_email,
                "password_hash": pw_hash,
                "salt": salt,
                "role": "MERCHANT_ADMIN",
                "business_name": "Kasimedu Harbour Marine Exports",
                "gstin": "33AABCK1234F1Z5",
                "harbor": "Kasimedu Fishing Harbour, Chennai",
                "verified": True,
                "created_at": ts,
            }
        )
        store.put_item(
            {
                "PK": f"USER#{DEMO_MERCHANT_ID}",
                "SK": "PROFILE",
                "user_id": DEMO_MERCHANT_ID,
                "email": merchant_email,
                "role": "MERCHANT_ADMIN",
                "business_name": "Kasimedu Harbour Marine Exports",
                "gstin": "33AABCK1234F1Z5",
                "harbor": "Kasimedu Fishing Harbour, Chennai",
                "city": "Chennai",
                "phone": "+91-98400-11223",
                "verified": True,
                "created_at": ts,
                "updated_at": ts,
            }
        )

    buyer_email = "buyer@marinahotel.in"
    if not store.get_item(f"EMAIL#{buyer_email}", "USER"):
        pw_hash, salt = hash_password("KadalBuyer#2026")
        store.put_item(
            {
                "PK": f"EMAIL#{buyer_email}",
                "SK": "USER",
                "user_id": DEMO_BUYER_ID,
                "email": buyer_email,
                "password_hash": pw_hash,
                "salt": salt,
                "role": "B2B_BUYER",
                "business_name": "Marina Bay Seafood Kitchen & Hotels",
                "gstin": "33AABCM5678G1Z9",
                "harbor": "Chennai Central Cold Hub",
                "verified": True,
                "created_at": ts,
            }
        )
        store.put_item(
            {
                "PK": f"USER#{DEMO_BUYER_ID}",
                "SK": "PROFILE",
                "user_id": DEMO_BUYER_ID,
                "email": buyer_email,
                "role": "B2B_BUYER",
                "business_name": "Marina Bay Seafood Kitchen & Hotels",
                "gstin": "33AABCM5678G1Z9",
                "harbor": "Chennai Central Cold Hub",
                "city": "Chennai",
                "phone": "+91-98401-44556",
                "saved_suppliers": ["Kasimedu Harbour Marine Exports"],
                "verified": True,
                "created_at": ts,
                "updated_at": ts,
            }
        )

    # 2. Seed today's Morning Catch Board if empty
    existing_catches, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="CATCH#", limit=5)
    created_lots: List[str] = []
    if not existing_catches:
        sample_lots = [
            {
                "catch_id": "lot-vanjaram-01",
                "species": "Vanjaram / Seer Fish",
                "grade": "Export Grade",
                "initial_kg": Decimal("180"),
                "available_kg": Decimal("135"),
                "sold_kg": Decimal("45"),
                "rate_per_kg": Decimal("890"),
                "landing_center": "Kasimedu Fishing Harbour, Chennai",
                "boat_name": "FV Bay Queen IV",
                "crate_weight_kg": Decimal("20"),
                "ice_charge_per_crate": Decimal("85"),
                "crate_deposit_per_crate": Decimal("250"),
                "freshness_badge": "Landed < 2h",
            },
            {
                "catch_id": "lot-tiger-prawns-02",
                "species": "Tiger Prawns (Jumbo)",
                "grade": "Export Grade",
                "initial_kg": Decimal("120"),
                "available_kg": Decimal("82"),
                "sold_kg": Decimal("38"),
                "rate_per_kg": Decimal("1150"),
                "landing_center": "Rameswaram Jetty",
                "boat_name": "FV Coromandel Star",
                "crate_weight_kg": Decimal("15"),
                "ice_charge_per_crate": Decimal("95"),
                "crate_deposit_per_crate": Decimal("250"),
                "freshness_badge": "Landed < 2h",
            },
            {
                "catch_id": "lot-white-pomfret-03",
                "species": "White Pomfret",
                "grade": "A-Grade",
                "initial_kg": Decimal("95"),
                "available_kg": Decimal("64"),
                "sold_kg": Decimal("31"),
                "rate_per_kg": Decimal("960"),
                "landing_center": "Nagapattinam Harbour",
                "boat_name": "FV Pearl Wave",
                "crate_weight_kg": Decimal("20"),
                "ice_charge_per_crate": Decimal("80"),
                "crate_deposit_per_crate": Decimal("200"),
                "freshness_badge": "Fresh Catch",
            },
            {
                "catch_id": "lot-red-snapper-04",
                "species": "Red Snapper",
                "grade": "A-Grade",
                "initial_kg": Decimal("150"),
                "available_kg": Decimal("118"),
                "sold_kg": Decimal("32"),
                "rate_per_kg": Decimal("540"),
                "landing_center": "Thoothukudi Fishing Harbour",
                "boat_name": "FV Gulf Mariner",
                "crate_weight_kg": Decimal("25"),
                "ice_charge_per_crate": Decimal("75"),
                "crate_deposit_per_crate": Decimal("200"),
                "freshness_badge": "Fresh Catch",
            },
            {
                "catch_id": "lot-mackerel-05",
                "species": "Indian Mackerel (Ayila)",
                "grade": "Local",
                "initial_kg": Decimal("260"),
                "available_kg": Decimal("210"),
                "sold_kg": Decimal("50"),
                "rate_per_kg": Decimal("240"),
                "landing_center": "Kochi Harbour",
                "boat_name": "FV Malabar Dawn",
                "crate_weight_kg": Decimal("25"),
                "ice_charge_per_crate": Decimal("60"),
                "crate_deposit_per_crate": Decimal("150"),
                "freshness_badge": "Fresh Catch",
            },
            {
                "catch_id": "lot-blue-crab-06",
                "species": "Blue Swimmer Crab",
                "grade": "Export Grade",
                "initial_kg": Decimal("60"),
                "available_kg": Decimal("18"),
                "sold_kg": Decimal("42"),
                "rate_per_kg": Decimal("680"),
                "landing_center": "Mandapam Landing Center",
                "boat_name": "FV Sea Crest",
                "crate_weight_kg": Decimal("12"),
                "ice_charge_per_crate": Decimal("90"),
                "crate_deposit_per_crate": Decimal("250"),
                "freshness_badge": "Closing Soon",
            },
        ]

        for lot in sample_lots:
            cid = lot["catch_id"]
            item = {
                "PK": f"MARKET#{date_str}",
                "SK": f"CATCH#{cid}",
                "GSI1PK": f"CATCH#{cid}",
                "GSI1SK": f"MARKET#{date_str}",
                "entity_type": "CATCH_LOT",
                "catch_id": cid,
                "market_date": date_str,
                "merchant_id": DEMO_MERCHANT_ID,
                "merchant_name": "Kasimedu Harbour Marine Exports",
                "merchant_gstin": "33AABCK1234F1Z5",
                "lot_status": "OPEN",
                "created_at": ts,
                "updated_at": ts,
                **lot,
            }
            store.put_item(item)
            created_lots.append(cid)

        # Seed a sample initial confirmed order for analytics and buyer history
        sample_order_id = "ord-seed-001"
        if not store.get_item(f"ORDER#{sample_order_id}", "METADATA"):
            store.put_item(
                {
                    "PK": f"ORDER#{sample_order_id}",
                    "SK": "METADATA",
                    "GSI1PK": f"BUYER#{DEMO_BUYER_ID}",
                    "GSI1SK": f"ORDER#{ts}#{sample_order_id}",
                    "GSI2PK": f"MARKET#{date_str}",
                    "GSI2SK": f"ORDER#{ts}#{sample_order_id}",
                    "entity_type": "ORDER",
                    "order_id": sample_order_id,
                    "challan_number": "KT-CH-SEED001",
                    "market_date": date_str,
                    "catch_id": "lot-vanjaram-01",
                    "species": "Vanjaram / Seer Fish",
                    "grade": "Export Grade",
                    "landing_center": "Kasimedu Fishing Harbour, Chennai",
                    "merchant_id": DEMO_MERCHANT_ID,
                    "merchant_name": "Kasimedu Harbour Marine Exports",
                    "merchant_gstin": "33AABCK1234F1Z5",
                    "buyer_id": DEMO_BUYER_ID,
                    "buyer_email": buyer_email,
                    "buyer_business_name": "Marina Bay Seafood Kitchen & Hotels",
                    "buyer_gstin": "33AABCM5678G1Z9",
                    "weight_kg": Decimal("40"),
                    "crates": 2,
                    "rate_per_kg": Decimal("890"),
                    "ice_charge_per_crate": Decimal("85"),
                    "crate_deposit_per_crate": Decimal("250"),
                    "net_fish_cost": Decimal("35600.00"),
                    "ice_charge": Decimal("170.00"),
                    "crate_deposit": Decimal("500.00"),
                    "subtotal": Decimal("36270.00"),
                    "gst_amount": Decimal("1813.50"),
                    "grand_total": Decimal("38083.50"),
                    "status": "DISPATCHED",
                    "created_at": ts,
                    "updated_at": ts,
                }
            )

        # Seed welcome / low-stock notifications
        store.put_item(
            {
                "PK": f"USER#{DEMO_MERCHANT_ID}",
                "SK": f"NOTIFICATION#{ts}#notif-m-01",
                "notification_id": "notif-m-01",
                "user_id": DEMO_MERCHANT_ID,
                "type": "LOW_STOCK",
                "title": "Low Stock: Blue Swimmer Crab",
                "message": "Only 18 kg remaining in lot-blue-crab-06 at Mandapam Landing Center.",
                "read": False,
                "created_at": ts,
            }
        )
        store.put_item(
            {
                "PK": f"USER#{DEMO_BUYER_ID}",
                "SK": f"NOTIFICATION#{ts}#notif-b-01",
                "notification_id": "notif-b-01",
                "user_id": DEMO_BUYER_ID,
                "type": "ORDER_DISPATCHED",
                "title": "Order Dispatched: Vanjaram / Seer Fish",
                "message": "40 kg (2 chilled crates) from Kasimedu Harbour Marine Exports is out for delivery.",
                "read": False,
                "created_at": ts,
            }
        )

    return {"market_date": date_str, "seeded_lots": created_lots}
