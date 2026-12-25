"""Exact Decimal / paise financial math for KadalTrade wholesale seafood orders."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict

from config import GST_RATE

TWO_DP = Decimal("0.01")
THREE_DP = Decimal("0.001")
GST_DECIMAL = Decimal(GST_RATE)


def to_decimal(value: Any, field_name: str = "value") -> Decimal:
    """Safely convert numeric or string input to Decimal."""
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{field_name} must be a valid number")
    try:
        return Decimal(str(value))
    except Exception as exc:
        raise ValueError(f"{field_name} must be a valid decimal number") from exc


def round_inr(amount: Decimal) -> Decimal:
    """Round an INR amount to 2 decimal places (paise precision)."""
    return amount.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def round_kg(weight: Decimal) -> Decimal:
    """Round weight in kilograms to 3 decimal places."""
    return weight.quantize(THREE_DP, rounding=ROUND_HALF_UP)


def to_paise(amount: Decimal) -> int:
    """Convert INR Decimal to integer paise."""
    return int((round_inr(amount) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def calculate_order_totals(
    *,
    weight_kg: Any,
    rate_per_kg: Any,
    crates: Any,
    ice_charge_per_crate: Any,
    crate_deposit_per_crate: Any,
) -> Dict[str, Any]:
    """Compute exact landed order cost in INR using Decimal arithmetic.

    Formula:
      net_fish_cost = weight_kg * rate_per_kg
      ice_charge    = crates * ice_charge_per_crate
      crate_deposit = crates * crate_deposit_per_crate
      subtotal      = net_fish_cost + ice_charge + crate_deposit
      gst_amount    = subtotal * 0.05
      grand_total   = subtotal + gst_amount
    """
    w = round_kg(to_decimal(weight_kg, "weight_kg"))
    r = round_inr(to_decimal(rate_per_kg, "rate_per_kg"))
    c = int(to_decimal(crates, "crates"))
    ice_rate = round_inr(to_decimal(ice_charge_per_crate, "ice_charge_per_crate"))
    dep_rate = round_inr(to_decimal(crate_deposit_per_crate, "crate_deposit_per_crate"))

    if w <= Decimal("0"):
        raise ValueError("weight_kg must be greater than 0")
    if r <= Decimal("0"):
        raise ValueError("rate_per_kg must be greater than 0")
    if c <= 0:
        raise ValueError("crates must be at least 1")
    if ice_rate < Decimal("0") or dep_rate < Decimal("0"):
        raise ValueError("crate charges cannot be negative")

    net_fish_cost = round_inr(w * r)
    ice_charge = round_inr(Decimal(c) * ice_rate)
    crate_deposit = round_inr(Decimal(c) * dep_rate)
    subtotal = round_inr(net_fish_cost + ice_charge + crate_deposit)
    gst_amount = round_inr(subtotal * GST_DECIMAL)
    grand_total = round_inr(subtotal + gst_amount)

    return {
        "weight_kg": w,
        "rate_per_kg": r,
        "crates": c,
        "ice_charge_per_crate": ice_rate,
        "crate_deposit_per_crate": dep_rate,
        "net_fish_cost": net_fish_cost,
        "ice_charge": ice_charge,
        "crate_deposit": crate_deposit,
        "subtotal": subtotal,
        "gst_rate": GST_DECIMAL,
        "gst_amount": gst_amount,
        "grand_total": grand_total,
        "grand_total_paise": to_paise(grand_total),
    }
