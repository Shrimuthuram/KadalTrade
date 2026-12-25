"""Kadal Market Assistant - deterministic live DynamoDB market intelligence."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List

from config import today_ist_str
from db import serialize_item


def answer_market_query(store: Any, question: str, role: str, user_id: str, market_date: str | None = None) -> Dict[str, Any]:
    """Answer natural-language questions using live KadalTrade market lots and orders."""
    date_str = market_date or today_ist_str()
    q = (question or "").strip().lower()

    catches, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="CATCH#", limit=100)
    if role == "MERCHANT_ADMIN":
        orders, _ = store.query(pk=f"MARKET#{date_str}", sk_prefix="ORDER#", index_name="GSI2", limit=200)
    else:
        orders, _ = store.query(pk=f"BUYER#{user_id}", sk_prefix="ORDER#", index_name="GSI1", limit=200)

    active_lots = [c for c in catches if c.get("lot_status") == "OPEN"]
    total_avail = sum(Decimal(str(c.get("available_kg", 0))) for c in catches)
    total_sold = sum(Decimal(str(c.get("sold_kg", 0))) for c in catches)
    total_landed = total_avail + total_sold
    sell_through = (total_sold / total_landed * Decimal("100")) if total_landed > 0 else Decimal("0")

    valid_orders = [o for o in orders if o.get("status") != "CANCELLED"]
    revenue = sum(Decimal(str(o.get("grand_total", 0))) for o in valid_orders)

    low_stock = [c for c in active_lots if Decimal(str(c.get("available_kg", 0))) <= Decimal("25")]
    top_species = sorted(catches, key=lambda c: Decimal(str(c.get("sold_kg", 0))), reverse=True)

    # Match intent
    if any(w in q for w in ("revenue", "sales", "earning", "spend", "total")):
        label = "Total Morning Wholesale Revenue" if role == "MERCHANT_ADMIN" else "Your Total Order Spend"
        answer = (
            f"{label} for {date_str} is INR {float(revenue):,.2f} across {len(valid_orders)} active orders. "
            f"Overall market sell-through is {float(sell_through):.1f}% ({float(total_sold):.1f} kg sold of {float(total_landed):.1f} kg)."
        )
    elif any(w in q for w in ("low", "stock", "scarce", "running out", "wastage", "unsold")):
        if low_stock:
            names = ", ".join(f"{c['species']} ({float(c['available_kg']):.1f} kg left)" for c in low_stock[:4])
            answer = f"Low-stock alert lots (<= 25 kg remaining): {names}."
        else:
            answer = (
                f"No lots are critically low right now. Total unsold catch across {len(active_lots)} open lots "
                f"is {float(total_avail):.1f} kg."
            )
    elif any(w in q for w in ("top", "best", "popular", "demand", "species", "selling")):
        if top_species:
            leaders = ", ".join(f"{c['species']} ({float(c.get('sold_kg', 0)):.1f} kg sold)" for c in top_species[:3])
            answer = f"Top moving species on {date_str}: {leaders}."
        else:
            answer = f"No catch lots have been published yet for {date_str}."
    elif any(w in q for w in ("price", "rate", "cheapest", "cost", "vanjaram", "prawn", "pomfret")):
        if catches:
            summary_parts: List[str] = []
            for c in catches[:5]:
                summary_parts.append(
                    f"{c['species']} ({c['grade']}): INR {float(c['rate_per_kg']):,.0f}/kg, {float(c['available_kg']):.1f} kg left"
                )
            answer = f"Live morning rates on {date_str}: " + " | ".join(summary_parts) + "."
        else:
            answer = f"No catch lots found for {date_str}."
    else:
        answer = (
            f"Kadal Market Snapshot ({date_str}): {len(active_lots)} open catch lots, "
            f"{float(total_avail):.1f} kg remaining, {float(total_sold):.1f} kg sold "
            f"({float(sell_through):.1f}% sell-through), and INR {float(revenue):,.2f} across {len(valid_orders)} orders."
        )

    return serialize_item(
        {
            "market_date": date_str,
            "engine": "kadal-analytics-python",
            "answer": answer,
            "metrics": {
                "open_lots": len(active_lots),
                "available_kg": total_avail,
                "sold_kg": total_sold,
                "sell_through_pct": round(float(sell_through), 1),
                "revenue_inr": revenue,
                "order_count": len(valid_orders),
            },
        }
    )
