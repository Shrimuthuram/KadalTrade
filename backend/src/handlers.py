"""Modular REST API handlers for KadalTrade."""

from __future__ import annotations

import csv
import io
import json
import os
import re
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import boto3

from assistant import answer_market_query
from auth import (
    AuthContext,
    AuthError,
    extract_auth_context,
    hash_password,
    require_role,
    sign_jwt,
    verify_password,
)
from config import (
    AWS_REGION,
    ORDER_TRANSITIONS,
    SNS_TOPIC_ARN,
    VALID_ORDER_STATUSES,
    VALID_ROLES,
    get_logger,
    log_event,
    now_ist_iso,
    today_ist_str,
)
from db import ConflictError, NotFoundError, get_store, serialize_item
from pdf_challan import store_challan_and_get_url, store_csv_report_and_get_url
from pricing import calculate_order_totals, round_inr, round_kg, to_decimal

logger = get_logger("kadaltrade.api")

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
    "Content-Type": "application/json",
}


class ValidationError(Exception):
    """Raised when request input fails validation (HTTP 400)."""


def response(status_code: int, body: Any) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps(serialize_item(body), default=str),
    }


def parse_json_body(event: Dict[str, Any]) -> Dict[str, Any]:
    raw = event.get("body")
    if raw is None or raw == "":
        return {}
    if isinstance(raw, dict):
        return raw
    if event.get("isBase64Encoded"):
        import base64

        raw = base64.b64decode(raw).decode("utf-8")
    try:
        data = json.loads(raw)
    except Exception as exc:
        raise ValidationError("Request body must be valid JSON") from exc
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object")
    return data


def extract_method_and_path(event: Dict[str, Any]) -> Tuple[str, str]:
    req_ctx = event.get("requestContext") or {}
    http_info = req_ctx.get("http") or {}
    method = (event.get("httpMethod") or http_info.get("method") or "GET").upper()
    path = event.get("path") or event.get("rawPath") or "/"
    # Strip stage prefix if REST API passes /prod/...
    stage = req_ctx.get("stage")
    if stage and stage != "$default" and path.startswith(f"/{stage}/"):
        path = path[len(stage) + 1 :]
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]
    return method, path


def get_query_params(event: Dict[str, Any]) -> Dict[str, str]:
    return dict(event.get("queryStringParameters") or {})


def publish_sns_alert(subject: str, message: str) -> None:
    topic_arn = os.environ.get("SNS_TOPIC_ARN", SNS_TOPIC_ARN)
    if not topic_arn:
        return
    try:
        sns = boto3.client("sns", region_name=os.environ.get("AWS_REGION", AWS_REGION))
        sns.publish(TopicArn=topic_arn, Subject=subject[:100], Message=message)
    except Exception as exc:
        log_event(logger, "warning", "sns_publish_skipped", error=str(exc))


def create_notification(store: Any, user_id: str, notif_type: str, title: str, message: str) -> Dict[str, Any]:
    ts = now_ist_iso()
    nid = f"notif-{uuid.uuid4().hex[:10]}"
    item = {
        "PK": f"USER#{user_id}",
        "SK": f"NOTIFICATION#{ts}#{nid}",
        "notification_id": nid,
        "user_id": user_id,
        "type": notif_type,
        "title": title,
        "message": message,
        "read": False,
        "created_at": ts,
    }
    store.put_item(item)
    return item


def _lookup_catch_by_id(store: Any, catch_id: str, market_date: Optional[str] = None) -> Dict[str, Any]:
    if market_date:
        item = store.get_item(f"MARKET#{market_date}", f"CATCH#{catch_id}")
        if item:
            return item
    # Use GSI1 (zero Scan) when date isn't known
    items, _ = store.query(pk=f"CATCH#{catch_id}", index_name="GSI1", limit=1)
    if not items:
        raise NotFoundError(f"Catch lot '{catch_id}' not found")
    return items[0]


# ----------------- Auth Handlers -----------------


def handle_register(store: Any, body: Dict[str, Any]) -> Dict[str, Any]:
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    role = str(body.get("role", "")).strip().upper()
    business_name = str(body.get("business_name", "")).strip()
    harbor = str(body.get("harbor", "")).strip() or "Chennai"
    city = str(body.get("city", "")).strip() or harbor
    gstin = str(body.get("gstin", "")).strip().upper()
    phone = str(body.get("phone", "")).strip()

    if not email or "@" not in email:
        raise ValidationError("Valid email address is required")
    if role not in VALID_ROLES:
        raise ValidationError(f"Role must be one of {', '.join(VALID_ROLES)}")
    if not business_name:
        raise ValidationError("Business name is required")
    if gstin and not re.match(r"^[0-9A-Z]{15}$", gstin):
        raise ValidationError("GSTIN must be a valid 15-character alphanumeric identifier")

    if store.get_item(f"EMAIL#{email}", "USER"):
        raise ConflictError("An account with this email already exists")

    pw_hash, salt = hash_password(password)
    user_id = f"usr-{uuid.uuid4().hex[:12]}"
    ts = now_ist_iso()

    store.put_item(
        {
            "PK": f"EMAIL#{email}",
            "SK": "USER",
            "user_id": user_id,
            "email": email,
            "password_hash": pw_hash,
            "salt": salt,
            "role": role,
            "business_name": business_name,
            "gstin": gstin,
            "harbor": harbor,
            "verified": True,
            "created_at": ts,
        },
        condition_absent=True,
    )
    profile = {
        "PK": f"USER#{user_id}",
        "SK": "PROFILE",
        "user_id": user_id,
        "email": email,
        "role": role,
        "business_name": business_name,
        "gstin": gstin,
        "harbor": harbor,
        "city": city,
        "phone": phone,
        "saved_suppliers": ["Kasimedu Harbour Marine Exports"],
        "verified": True,
        "created_at": ts,
        "updated_at": ts,
    }
    store.put_item(profile)

    token = sign_jwt(
        {
            "sub": user_id,
            "email": email,
            "role": role,
            "business_name": business_name,
            "gstin": gstin,
        }
    )
    create_notification(
        store,
        user_id,
        "WELCOME",
        "Welcome to KadalTrade",
        f"Your {role} account for {business_name} is active.",
    )
    return response(201, {"token": token, "user": profile})


def handle_login(store: Any, body: Dict[str, Any]) -> Dict[str, Any]:
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    if not email or not password:
        raise ValidationError("Email and password are required")

    user_auth = store.get_item(f"EMAIL#{email}", "USER")
    if not user_auth or not verify_password(password, user_auth["password_hash"], user_auth["salt"]):
        raise AuthError("Invalid email or password", 401)

    profile = store.get_item(f"USER#{user_auth['user_id']}", "PROFILE") or {
        "user_id": user_auth["user_id"],
        "email": email,
        "role": user_auth["role"],
        "business_name": user_auth.get("business_name", ""),
        "gstin": user_auth.get("gstin", ""),
        "harbor": user_auth.get("harbor", ""),
    }
    token = sign_jwt(
        {
            "sub": user_auth["user_id"],
            "email": email,
            "role": user_auth["role"],
            "business_name": profile.get("business_name", ""),
            "gstin": profile.get("gstin", ""),
        }
    )
    return response(200, {"token": token, "user": profile})


def handle_forgot_password(store: Any, body: Dict[str, Any]) -> Dict[str, Any]:
    email = str(body.get("email", "")).strip().lower()
    new_password = str(body.get("new_password", ""))
    if not email:
        raise ValidationError("Email is required")
    user_auth = store.get_item(f"EMAIL#{email}", "USER")
    if not user_auth:
        return response(200, {"message": "If the account exists, reset instructions have been issued."})
    if new_password:
        pw_hash, salt = hash_password(new_password)
        store.update_item_fields(f"EMAIL#{email}", "USER", {"password_hash": pw_hash, "salt": salt})
        return response(200, {"message": "Password updated successfully. You may now sign in."})
    return response(200, {"message": "Reset code verified for demo/lab mode. Enter a new password to reset."})


def handle_verify_email(store: Any, body: Dict[str, Any]) -> Dict[str, Any]:
    email = str(body.get("email", "")).strip().lower()
    if not email:
        raise ValidationError("Email is required")
    user_auth = store.get_item(f"EMAIL#{email}", "USER")
    if user_auth:
        store.update_item_fields(f"EMAIL#{email}", "USER", {"verified": True})
    return response(200, {"email": email, "verified": True})


# ----------------- Catch Handlers -----------------


def handle_list_catches(store: Any, params: Dict[str, str]) -> Dict[str, Any]:
    market_date = params.get("date") or today_ist_str()
    species_filter = (params.get("species") or "").strip().lower()
    grade_filter = (params.get("grade") or "").strip().lower()
    status_filter = (params.get("status") or "").strip().upper()
    limit = min(max(int(params.get("limit", "50")), 1), 100)
    cursor = params.get("cursor")

    items, next_cursor = store.query(
        pk=f"MARKET#{market_date}",
        sk_prefix="CATCH#",
        limit=limit,
        cursor=cursor,
    )
    filtered = []
    for item in items:
        if species_filter and species_filter not in str(item.get("species", "")).lower():
            continue
        if grade_filter and grade_filter != str(item.get("grade", "")).lower():
            continue
        if status_filter and status_filter != str(item.get("lot_status", "")).upper():
            continue
        filtered.append(item)

    return response(
        200,
        {
            "market_date": market_date,
            "items": filtered,
            "count": len(filtered),
            "next_cursor": next_cursor,
        },
    )


def handle_get_catch(store: Any, catch_id: str, params: Dict[str, str]) -> Dict[str, Any]:
    item = _lookup_catch_by_id(store, catch_id, params.get("date"))
    return response(200, {"item": item})


def handle_create_catch(store: Any, ctx: AuthContext, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(ctx, "MERCHANT_ADMIN")
    species = str(body.get("species", "")).strip()
    grade = str(body.get("grade", "A-Grade")).strip()
    landing_center = str(body.get("landing_center", "")).strip()
    boat_name = str(body.get("boat_name", "")).strip() or "Coastal Trawler"
    market_date = str(body.get("market_date") or today_ist_str())

    if not species:
        raise ValidationError("species is required")
    if not landing_center:
        raise ValidationError("landing_center is required")

    available_kg = round_kg(to_decimal(body.get("available_kg"), "available_kg"))
    rate_per_kg = round_inr(to_decimal(body.get("rate_per_kg"), "rate_per_kg"))
    crate_weight_kg = round_kg(to_decimal(body.get("crate_weight_kg", 20), "crate_weight_kg"))
    ice_charge_per_crate = round_inr(to_decimal(body.get("ice_charge_per_crate", 80), "ice_charge_per_crate"))
    crate_deposit_per_crate = round_inr(to_decimal(body.get("crate_deposit_per_crate", 200), "crate_deposit_per_crate"))

    if available_kg <= Decimal("0") or rate_per_kg <= Decimal("0"):
        raise ValidationError("available_kg and rate_per_kg must be greater than 0")

    profile = store.get_item(f"USER#{ctx.user_id}", "PROFILE") or {}
    merchant_name = ctx.business_name or profile.get("business_name") or "KadalTrade Merchant"
    merchant_gstin = ctx.gstin or profile.get("gstin") or "33AABCK1234F1Z5"

    catch_id = f"lot-{uuid.uuid4().hex[:10]}"
    ts = now_ist_iso()
    freshness = str(body.get("freshness_badge") or "Landed < 2h")

    item = {
        "PK": f"MARKET#{market_date}",
        "SK": f"CATCH#{catch_id}",
        "GSI1PK": f"CATCH#{catch_id}",
        "GSI1SK": f"MARKET#{market_date}",
        "entity_type": "CATCH_LOT",
        "catch_id": catch_id,
        "market_date": market_date,
        "merchant_id": ctx.user_id,
        "merchant_name": merchant_name,
        "merchant_gstin": merchant_gstin,
        "species": species,
        "grade": grade,
        "initial_kg": available_kg,
        "available_kg": available_kg,
        "sold_kg": Decimal("0"),
        "rate_per_kg": rate_per_kg,
        "landing_center": landing_center,
        "boat_name": boat_name,
        "crate_weight_kg": crate_weight_kg,
        "ice_charge_per_crate": ice_charge_per_crate,
        "crate_deposit_per_crate": crate_deposit_per_crate,
        "freshness_badge": freshness,
        "lot_status": "OPEN",
        "created_at": ts,
        "updated_at": ts,
    }
    store.put_item(item)
    log_event(logger, "info", "catch_lot_published", catch_id=catch_id, merchant_id=ctx.user_id, species=species)
    return response(201, {"item": item})


def handle_update_catch(store: Any, ctx: AuthContext, catch_id: str, body: Dict[str, Any], params: Dict[str, str]) -> Dict[str, Any]:
    require_role(ctx, "MERCHANT_ADMIN")
    existing = _lookup_catch_by_id(store, catch_id, params.get("date") or body.get("market_date"))
    market_date = existing["market_date"]

    updates: Dict[str, Any] = {"updated_at": now_ist_iso()}
    old_rate = Decimal(str(existing["rate_per_kg"]))

    if "rate_per_kg" in body:
        new_rate = round_inr(to_decimal(body["rate_per_kg"], "rate_per_kg"))
        if new_rate <= Decimal("0"):
            raise ValidationError("rate_per_kg must be greater than 0")
        updates["rate_per_kg"] = new_rate
        if new_rate < old_rate:
            publish_sns_alert(
                f"KadalTrade Price Drop: {existing['species']}",
                f"{existing['species']} dropped from INR {old_rate}/kg to INR {new_rate}/kg at {existing['landing_center']}.",
            )
    if "available_kg" in body:
        new_avail = round_kg(to_decimal(body["available_kg"], "available_kg"))
        if new_avail < Decimal("0"):
            raise ValidationError("available_kg cannot be negative")
        updates["available_kg"] = new_avail
    if "lot_status" in body:
        st = str(body["lot_status"]).upper()
        if st not in ("OPEN", "CLOSED"):
            raise ValidationError("lot_status must be OPEN or CLOSED")
        updates["lot_status"] = st
    for field in ("grade", "freshness_badge", "landing_center", "boat_name"):
        if field in body and str(body[field]).strip():
            updates[field] = str(body[field]).strip()
    for num_field in ("ice_charge_per_crate", "crate_deposit_per_crate"):
        if num_field in body:
            updates[num_field] = round_inr(to_decimal(body[num_field], num_field))

    updated = store.update_item_fields(f"MARKET#{market_date}", f"CATCH#{catch_id}", updates)
    return response(200, {"item": updated})


def handle_delete_catch(store: Any, ctx: AuthContext, catch_id: str, params: Dict[str, str]) -> Dict[str, Any]:
    require_role(ctx, "MERCHANT_ADMIN")
    existing = _lookup_catch_by_id(store, catch_id, params.get("date"))
    updated = store.update_item_fields(
        f"MARKET#{existing['market_date']}",
        f"CATCH#{catch_id}",
        {"lot_status": "CLOSED", "updated_at": now_ist_iso()},
    )
    return response(200, {"message": "Catch lot archived/closed", "item": updated})


# ----------------- Order Handlers -----------------


def handle_place_order(store: Any, ctx: AuthContext, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(ctx, "B2B_BUYER")
    catch_id = str(body.get("catch_id", "")).strip()
    if not catch_id:
        raise ValidationError("catch_id is required")

    catch_item = _lookup_catch_by_id(store, catch_id, body.get("market_date"))
    market_date = catch_item["market_date"]

    crates = int(to_decimal(body.get("crates", 1), "crates"))
    if "weight_kg" in body and body["weight_kg"] is not None:
        weight_kg = round_kg(to_decimal(body["weight_kg"], "weight_kg"))
    else:
        weight_kg = round_kg(Decimal(crates) * Decimal(str(catch_item.get("crate_weight_kg", 20))))

    totals = calculate_order_totals(
        weight_kg=weight_kg,
        rate_per_kg=catch_item["rate_per_kg"],
        crates=crates,
        ice_charge_per_crate=catch_item.get("ice_charge_per_crate", 80),
        crate_deposit_per_crate=catch_item.get("crate_deposit_per_crate", 200),
    )

    # CRITICAL ATOMIC CONCURRENCY LOCK
    updated_catch = store.deduct_catch_stock(market_date, catch_id, totals["weight_kg"])

    buyer_profile = store.get_item(f"USER#{ctx.user_id}", "PROFILE") or {}
    buyer_business = ctx.business_name or buyer_profile.get("business_name") or "B2B Buyer"
    buyer_gstin = ctx.gstin or buyer_profile.get("gstin") or "UNREGISTERED-B2B"

    order_id = f"ord-{uuid.uuid4().hex[:10]}"
    challan_no = f"KT-CH-{order_id[4:12].upper()}"
    ts = now_ist_iso()

    order_item = {
        "PK": f"ORDER#{order_id}",
        "SK": "METADATA",
        "GSI1PK": f"BUYER#{ctx.user_id}",
        "GSI1SK": f"ORDER#{ts}#{order_id}",
        "GSI2PK": f"MARKET#{market_date}",
        "GSI2SK": f"ORDER#{ts}#{order_id}",
        "entity_type": "ORDER",
        "order_id": order_id,
        "challan_number": challan_no,
        "market_date": market_date,
        "catch_id": catch_id,
        "species": catch_item["species"],
        "grade": catch_item["grade"],
        "landing_center": catch_item["landing_center"],
        "merchant_id": catch_item["merchant_id"],
        "merchant_name": catch_item.get("merchant_name", "KadalTrade Merchant"),
        "merchant_gstin": catch_item.get("merchant_gstin", "33AABCK1234F1Z5"),
        "buyer_id": ctx.user_id,
        "buyer_email": ctx.email or buyer_profile.get("email", ""),
        "buyer_business_name": buyer_business,
        "buyer_gstin": buyer_gstin,
        "delivery_notes": str(body.get("delivery_notes", "")).strip(),
        "status": "CONFIRMED",
        "created_at": ts,
        "updated_at": ts,
        **totals,
    }
    store.put_item(order_item)

    # Notifications & alerts
    create_notification(
        store,
        ctx.user_id,
        "ORDER_CONFIRMED",
        f"Order Confirmed: {catch_item['species']}",
        f"Locked {float(totals['weight_kg']):.1f} kg ({crates} crates) for INR {float(totals['grand_total']):,.2f}. Challan: {challan_no}",
    )
    create_notification(
        store,
        catch_item["merchant_id"],
        "NEW_ORDER",
        f"New B2B Order from {buyer_business}",
        f"{float(totals['weight_kg']):.1f} kg of {catch_item['species']} ordered (Order {order_id}).",
    )

    remaining = Decimal(str(updated_catch["available_kg"]))
    if remaining == Decimal("0"):
        create_notification(
            store,
            catch_item["merchant_id"],
            "SOLD_OUT",
            f"Sold Out: {catch_item['species']}",
            f"Catch lot {catch_id} is now 100% sold out.",
        )
        publish_sns_alert(
            f"KadalTrade Sold Out: {catch_item['species']}",
            f"Lot {catch_id} at {catch_item['landing_center']} has sold out.",
        )
    elif remaining <= Decimal("20"):
        create_notification(
            store,
            catch_item["merchant_id"],
            "LOW_STOCK",
            f"Low Stock Alert: {catch_item['species']}",
            f"Only {float(remaining):.1f} kg remaining in lot {catch_id}.",
        )

    log_event(
        logger,
        "info",
        "order_placed",
        order_id=order_id,
        catch_id=catch_id,
        buyer_id=ctx.user_id,
        weight_kg=str(totals["weight_kg"]),
        grand_total=str(totals["grand_total"]),
    )
    return response(201, {"order": order_item, "remaining_kg": remaining})


def handle_list_orders(store: Any, ctx: AuthContext, params: Dict[str, str]) -> Dict[str, Any]:
    limit = min(max(int(params.get("limit", "50")), 1), 100)
    cursor = params.get("cursor")
    market_date = params.get("date") or today_ist_str()

    if ctx.role == "MERCHANT_ADMIN":
        items, next_cursor = store.query(
            pk=f"MARKET#{market_date}",
            sk_prefix="ORDER#",
            index_name="GSI2",
            limit=limit,
            cursor=cursor,
            scan_forward=False,
        )
    else:
        items, next_cursor = store.query(
            pk=f"BUYER#{ctx.user_id}",
            sk_prefix="ORDER#",
            index_name="GSI1",
            limit=limit,
            cursor=cursor,
            scan_forward=False,
        )

    status_filter = (params.get("status") or "").strip().upper()
    if status_filter:
        items = [o for o in items if o.get("status") == status_filter]

    return response(200, {"items": items, "count": len(items), "next_cursor": next_cursor})


def _get_authorized_order(store: Any, ctx: AuthContext, order_id: str) -> Dict[str, Any]:
    order = store.get_item(f"ORDER#{order_id}", "METADATA")
    if not order:
        raise NotFoundError(f"Order '{order_id}' not found")
    if ctx.role == "B2B_BUYER" and order.get("buyer_id") != ctx.user_id:
        raise AuthError("Forbidden: you can only access your own orders", 403)
    return order


def handle_get_order(store: Any, ctx: AuthContext, order_id: str) -> Dict[str, Any]:
    order = _get_authorized_order(store, ctx, order_id)
    return response(200, {"order": order})


def handle_update_order_status(store: Any, ctx: AuthContext, order_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    require_role(ctx, "MERCHANT_ADMIN")
    new_status = str(body.get("status", "")).strip().upper()
    if new_status not in VALID_ORDER_STATUSES:
        raise ValidationError(f"status must be one of {', '.join(VALID_ORDER_STATUSES)}")

    allowed_from = tuple(k for k, nxt in ORDER_TRANSITIONS.items() if new_status in nxt)
    if not allowed_from:
        raise ConflictError(f"No valid transition into status '{new_status}'")

    updated_order = store.update_order_status_atomic(order_id, new_status, allowed_from, ctx.user_id)

    if new_status == "CANCELLED":
        qty = Decimal(str(updated_order["weight_kg"]))
        store.restore_catch_stock(updated_order["market_date"], updated_order["catch_id"], qty)
        log_event(logger, "info", "order_cancelled_stock_restored", order_id=order_id, restored_kg=str(qty))

    create_notification(
        store,
        updated_order["buyer_id"],
        f"ORDER_{new_status}",
        f"Order {new_status}: {updated_order['species']}",
        f"Order {order_id} status updated to {new_status}.",
    )
    return response(200, {"order": updated_order})


def handle_get_challan(store: Any, ctx: AuthContext, order_id: str) -> Dict[str, Any]:
    order = _get_authorized_order(store, ctx, order_id)
    result = store_challan_and_get_url(order)
    return response(200, {"order_id": order_id, **result})


# ----------------- Analytics, Dashboard, Reports -----------------


def handle_dashboard_summary(store: Any, ctx: AuthContext, params: Dict[str, str]) -> Dict[str, Any]:
    date_str = params.get("date") or today_ist_str()
    catches, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="CATCH#", limit=100)

    if ctx.role == "MERCHANT_ADMIN":
        orders, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="ORDER#", index_name="GSI2", limit=200)
        active_orders = [o for o in orders if o.get("status") != "CANCELLED"]
        revenue = sum((Decimal(str(o.get("grand_total", 0))) for o in active_orders), Decimal("0"))
        pending_dispatches = sum(1 for o in active_orders if o.get("status") in ("CONFIRMED", "PACKED"))
        total_avail = sum((Decimal(str(c.get("available_kg", 0))) for c in catches), Decimal("0"))
        total_sold = sum((Decimal(str(c.get("sold_kg", 0))) for c in catches), Decimal("0"))
        total_landed = total_avail + total_sold
        sell_through = (total_sold / total_landed * Decimal("100")) if total_landed > 0 else Decimal("0")
        return response(
            200,
            {
                "role": ctx.role,
                "market_date": date_str,
                "kpis": {
                    "morning_revenue_inr": round_inr(revenue),
                    "active_lots": sum(1 for c in catches if c.get("lot_status") == "OPEN"),
                    "sell_through_pct": round(float(sell_through), 1),
                    "pending_dispatches": pending_dispatches,
                    "total_orders": len(active_orders),
                    "available_kg": total_avail,
                    "sold_kg": total_sold,
                },
            },
        )

    # Buyer KPIs
    orders, _ = store.query(pk=f"BUYER#{ctx.user_id}", sk_prefix="ORDER#", index_name="GSI1", limit=200)
    active_orders = [o for o in orders if o.get("status") not in ("CANCELLED", "DELIVERED")]
    today_spend = sum(
        (
            Decimal(str(o.get("grand_total", 0)))
            for o in orders
            if o.get("market_date") == date_str and o.get("status") != "CANCELLED"
        ),
        Decimal("0"),
    )
    available_volume = sum(
        (Decimal(str(c.get("available_kg", 0))) for c in catches if c.get("lot_status") == "OPEN"),
        Decimal("0"),
    )
    profile = store.get_item(f"USER#{ctx.user_id}", "PROFILE") or {}
    saved_suppliers = profile.get("saved_suppliers") or ["Kasimedu Harbour Marine Exports"]
    return response(
        200,
        {
            "role": ctx.role,
            "market_date": date_str,
            "kpis": {
                "active_orders": len(active_orders),
                "today_spend_inr": round_inr(today_spend),
                "available_catch_kg": available_volume,
                "saved_suppliers_count": len(saved_suppliers),
                "total_orders": len(orders),
            },
        },
    )


def handle_market_analytics(store: Any, ctx: AuthContext, params: Dict[str, str]) -> Dict[str, Any]:
    date_str = params.get("date") or today_ist_str()
    catches, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="CATCH#", limit=100)
    orders, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="ORDER#", index_name="GSI2", limit=200)

    species_breakdown: Dict[str, Dict[str, Any]] = {}
    total_avail = Decimal("0")
    total_sold = Decimal("0")
    for c in catches:
        sp = c["species"]
        avail = Decimal(str(c.get("available_kg", 0)))
        sold = Decimal(str(c.get("sold_kg", 0)))
        rate = Decimal(str(c.get("rate_per_kg", 0)))
        total_avail += avail
        total_sold += sold
        entry = species_breakdown.setdefault(
            sp,
            {"species": sp, "sold_kg": Decimal("0"), "available_kg": Decimal("0"), "est_revenue_inr": Decimal("0")},
        )
        entry["sold_kg"] += sold
        entry["available_kg"] += avail
        entry["est_revenue_inr"] += round_inr(sold * rate)

    active_orders = [o for o in orders if o.get("status") != "CANCELLED"]
    total_revenue = sum((Decimal(str(o.get("grand_total", 0))) for o in active_orders), Decimal("0"))
    total_landed = total_avail + total_sold
    sell_through_pct = round(float(total_sold / total_landed * 100), 1) if total_landed > 0 else 0.0
    unsold_pct = round(100.0 - sell_through_pct, 1) if total_landed > 0 else 0.0

    # Hourly order trend for Recharts area chart
    hourly_buckets: Dict[str, Dict[str, Any]] = {}
    for o in active_orders:
        hour_label = str(o.get("created_at", ""))[11:13] or "06"
        key = f"{hour_label}:00"
        b = hourly_buckets.setdefault(key, {"hour": key, "revenue_inr": Decimal("0"), "orders": 0})
        b["revenue_inr"] += Decimal(str(o.get("grand_total", 0)))
        b["orders"] += 1

    return response(
        200,
        {
            "market_date": date_str,
            "summary": {
                "total_revenue_inr": round_inr(total_revenue),
                "total_landed_kg": total_landed,
                "total_sold_kg": total_sold,
                "total_unsold_kg": total_avail,
                "sell_through_pct": sell_through_pct,
                "unsold_wastage_pct": unsold_pct,
                "active_orders": len(active_orders),
            },
            "species_demand": sorted(species_breakdown.values(), key=lambda x: x["sold_kg"], reverse=True),
            "hourly_revenue": sorted(hourly_buckets.values(), key=lambda x: x["hour"]),
            "sell_vs_unsold": [
                {"name": "Sold Catch (kg)", "value": float(total_sold)},
                {"name": "Remaining Unsold (kg)", "value": float(total_avail)},
            ],
        },
    )


def handle_export_report(store: Any, ctx: AuthContext, params: Dict[str, str]) -> Dict[str, Any]:
    date_str = params.get("date") or today_ist_str()
    if ctx.role == "MERCHANT_ADMIN":
        orders, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="ORDER#", index_name="GSI2", limit=500)
    else:
        orders, _ = store.query(pk=f"BUYER#{ctx.user_id}", sk_prefix="ORDER#", index_name="GSI1", limit=500)

    catches, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="CATCH#", limit=200)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["KADALTRADE DAILY CATCH & SALES LEDGER", f"Date: {date_str} (IST)", f"Role: {ctx.role}"])
    writer.writerow([])
    writer.writerow(["--- MORNING CATCH LOTS ---"])
    writer.writerow(["Catch ID", "Species", "Grade", "Harbor", "Rate/kg (INR)", "Available (kg)", "Sold (kg)", "Status"])
    for c in catches:
        writer.writerow(
            [
                c.get("catch_id"),
                c.get("species"),
                c.get("grade"),
                c.get("landing_center"),
                c.get("rate_per_kg"),
                c.get("available_kg"),
                c.get("sold_kg"),
                c.get("lot_status"),
            ]
        )

    writer.writerow([])
    writer.writerow(["--- ORDERS LEDGER ---"])
    writer.writerow(
        ["Order ID", "Challan #", "Buyer", "Species", "Weight (kg)", "Crates", "Subtotal", "GST (5%)", "Grand Total (INR)", "Status", "Created At"]
    )
    for o in orders:
        writer.writerow(
            [
                o.get("order_id"),
                o.get("challan_number"),
                o.get("buyer_business_name"),
                o.get("species"),
                o.get("weight_kg"),
                o.get("crates"),
                o.get("subtotal"),
                o.get("gst_amount"),
                o.get("grand_total"),
                o.get("status"),
                o.get("created_at"),
            ]
        )

    filename = f"kadaltrade-ledger-{date_str}-{ctx.role.lower()}.csv"
    res = store_csv_report_and_get_url(buf.getvalue(), filename)
    return response(200, res)


# ----------------- Notifications, Profile, Assistant, Reconciliation -----------------


def handle_list_notifications(store: Any, ctx: AuthContext, params: Dict[str, str]) -> Dict[str, Any]:
    limit = min(max(int(params.get("limit", "50")), 1), 100)
    items, next_cursor = store.query(
        pk=f"USER#{ctx.user_id}",
        sk_prefix="NOTIFICATION#",
        limit=limit,
        cursor=params.get("cursor"),
        scan_forward=False,
    )
    unread_count = sum(1 for n in items if not n.get("read"))
    return response(200, {"items": items, "unread_count": unread_count, "next_cursor": next_cursor})


def handle_mark_notification_read(store: Any, ctx: AuthContext, notif_id: str) -> Dict[str, Any]:
    items, _ = store.query(pk=f"USER#{ctx.user_id}", sk_prefix="NOTIFICATION#", limit=100)
    target = next((n for n in items if n.get("notification_id") == notif_id), None)
    if not target:
        raise NotFoundError(f"Notification '{notif_id}' not found")
    updated = store.update_item_fields(target["PK"], target["SK"], {"read": True})
    return response(200, {"item": updated})


def handle_get_profile(store: Any, ctx: AuthContext) -> Dict[str, Any]:
    profile = store.get_item(f"USER#{ctx.user_id}", "PROFILE")
    if not profile:
        profile = {
            "user_id": ctx.user_id,
            "email": ctx.email,
            "role": ctx.role,
            "business_name": ctx.business_name,
            "gstin": ctx.gstin,
            "harbor": "Chennai",
            "city": "Chennai",
        }
    return response(200, {"profile": profile})


def handle_update_profile(store: Any, ctx: AuthContext, body: Dict[str, Any]) -> Dict[str, Any]:
    allowed_fields = ("business_name", "gstin", "harbor", "city", "phone", "saved_suppliers")
    updates: Dict[str, Any] = {"updated_at": now_ist_iso()}
    for f in allowed_fields:
        if f in body:
            if f == "gstin" and body[f] and not re.match(r"^[0-9A-Z]{15}$", str(body[f]).strip().upper()):
                raise ValidationError("GSTIN must be 15 alphanumeric characters")
            updates[f] = str(body[f]).strip().upper() if f == "gstin" else body[f]

    existing = store.get_item(f"USER#{ctx.user_id}", "PROFILE")
    if not existing:
        item = {
            "PK": f"USER#{ctx.user_id}",
            "SK": "PROFILE",
            "user_id": ctx.user_id,
            "email": ctx.email,
            "role": ctx.role,
            **updates,
        }
        store.put_item(item)
        return response(200, {"profile": item})

    updated = store.update_item_fields(f"USER#{ctx.user_id}", "PROFILE", updates)
    return response(200, {"profile": updated})


def handle_reconcile(store: Any, market_date: Optional[str] = None) -> Dict[str, Any]:
    date_str = market_date or today_ist_str()
    catches, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="CATCH#", limit=200)
    closed_count = 0
    unsold_kg = Decimal("0")
    for c in catches:
        unsold_kg += Decimal(str(c.get("available_kg", 0)))
        if c.get("lot_status") == "OPEN":
            store.update_item_fields(c["PK"], c["SK"], {"lot_status": "CLOSED", "updated_at": now_ist_iso()})
            closed_count += 1
    log_event(
        logger,
        "info",
        "eod_reconciliation_complete",
        market_date=date_str,
        closed_lots=closed_count,
        unsold_kg=str(unsold_kg),
    )
    return response(200, {"market_date": date_str, "closed_lots": closed_count, "unsold_kg": unsold_kg})


# ----------------- Main HTTP Router -----------------


def route_request(event: Dict[str, Any]) -> Dict[str, Any]:
    method, path = extract_method_and_path(event)
    if method == "OPTIONS":
        return {"statusCode": 200, "headers": CORS_HEADERS, "body": ""}

    store = get_store()
    params = get_query_params(event)

    try:
        # Public routes
        if method == "GET" and path == "/health":
            return response(200, {"status": "ok", "service": "KadalTrade API", "timestamp_ist": now_ist_iso()})
        if method == "POST" and path == "/auth/register":
            return handle_register(store, parse_json_body(event))
        if method == "POST" and path == "/auth/login":
            return handle_login(store, parse_json_body(event))
        if method == "POST" and path == "/auth/forgot-password":
            return handle_forgot_password(store, parse_json_body(event))
        if method == "POST" and path == "/auth/verify-email":
            return handle_verify_email(store, parse_json_body(event))
        if method == "GET" and path == "/catches":
            return handle_list_catches(store, params)
        if method == "GET" and re.fullmatch(r"/catches/[^/]+", path):
            catch_id = path.split("/")[2]
            return handle_get_catch(store, catch_id, params)

        # Protected routes (verify JWT / Cognito claims)
        ctx = extract_auth_context(event)

        if method == "POST" and path == "/catches":
            return handle_create_catch(store, ctx, parse_json_body(event))
        if method == "PUT" and re.fullmatch(r"/catches/[^/]+", path):
            return handle_update_catch(store, ctx, path.split("/")[2], parse_json_body(event), params)
        if method == "DELETE" and re.fullmatch(r"/catches/[^/]+", path):
            return handle_delete_catch(store, ctx, path.split("/")[2], params)

        if method == "POST" and path == "/orders":
            return handle_place_order(store, ctx, parse_json_body(event))
        if method == "GET" and path == "/orders":
            return handle_list_orders(store, ctx, params)
        if method == "GET" and re.fullmatch(r"/orders/[^/]+", path):
            return handle_get_order(store, ctx, path.split("/")[2])
        if method == "PUT" and re.fullmatch(r"/orders/[^/]+/status", path):
            return handle_update_order_status(store, ctx, path.split("/")[2], parse_json_body(event))
        if method == "GET" and re.fullmatch(r"/orders/[^/]+/challan", path):
            return handle_get_challan(store, ctx, path.split("/")[2])

        if method == "GET" and path == "/dashboard/summary":
            return handle_dashboard_summary(store, ctx, params)
        if method == "GET" and path == "/analytics/market":
            return handle_market_analytics(store, ctx, params)
        if method == "GET" and path == "/reports/export":
            return handle_export_report(store, ctx, params)

        if method == "GET" and path == "/notifications":
            return handle_list_notifications(store, ctx, params)
        if method == "PUT" and re.fullmatch(r"/notifications/[^/]+/read", path):
            return handle_mark_notification_read(store, ctx, path.split("/")[2])

        if method == "GET" and path == "/profile":
            return handle_get_profile(store, ctx)
        if method == "PUT" and path == "/profile":
            return handle_update_profile(store, ctx, parse_json_body(event))

        if method == "POST" and path == "/assistant/query":
            body = parse_json_body(event)
            return response(
                200,
                answer_market_query(store, str(body.get("question", "")), ctx.role, ctx.user_id, body.get("date")),
            )
        if method == "POST" and path == "/reconcile":
            require_role(ctx, "MERCHANT_ADMIN")
            return handle_reconcile(store, parse_json_body(event).get("date"))

        return response(404, {"error": f"Route {method} {path} not found"})

    except AuthError as exc:
        return response(exc.status_code, {"error": exc.message})
    except (ValidationError, ValueError) as exc:
        return response(400, {"error": str(exc)})
    except NotFoundError as exc:
        return response(404, {"error": str(exc)})
    except ConflictError as exc:
        return response(409, {"error": str(exc)})
    except Exception as exc:
        log_event(logger, "error", "unhandled_exception", method=method, path=path, error=str(exc))
        return response(500, {"error": "Internal server error"})
