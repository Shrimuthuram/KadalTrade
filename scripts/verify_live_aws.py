"""End-to-end live AWS verification against deployed Lambda + DynamoDB + S3."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / "frontend" / ".env"


def load_api_url() -> str:
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("VITE_API_BASE_URL="):
            return line.split("=", 1)[1].strip().rstrip("/")
    raise RuntimeError("VITE_API_BASE_URL not found in frontend/.env")


def http_json(base: str, method: str, path: str, body=None, token: str | None = None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{base}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            return exc.code, json.loads(raw)
        except Exception:
            return exc.code, {"raw": raw}


def main() -> None:
    base = load_api_url()
    print(f"Verifying live AWS API at {base} ...")

    st, health = http_json(base, "GET", "/health")
    assert st == 200 and health["status"] == "ok", f"Health failed: {st} {health}"
    print("1. GET /health -> 200 OK")

    st, catches = http_json(base, "GET", "/catches")
    assert st == 200 and catches["count"] >= 6, f"Seeded catches check failed: {st} {catches}"
    print(f"2. GET /catches -> 200 OK ({catches['count']} seeded morning lots)")

    st_m, m_login = http_json(base, "POST", "/auth/login", {"email": "merchant@kadaltrade.in", "password": "KadalMerchant#2026"})
    st_b, b_login = http_json(base, "POST", "/auth/login", {"email": "buyer@marinahotel.in", "password": "KadalBuyer#2026"})
    assert st_m == 200 and st_b == 200, "Demo login failed"
    m_tok = m_login["token"]
    b_tok = b_login["token"]
    print("3. Merchant & Buyer JWT login -> 200 OK")

    st_rbac, _ = http_json(
        base,
        "POST",
        "/catches",
        {"species": "Blocked", "available_kg": 10, "rate_per_kg": 100, "landing_center": "Test"},
        token=b_tok,
    )
    assert st_rbac == 403, f"Expected 403 RBAC failure, got {st_rbac}"
    print("4. RBAC Buyer POST /catches -> 403 Forbidden")

    # Live DynamoDB Concurrency Race Test (20 kg scarce lot, 8 concurrent threads)
    st_lot, lot_res = http_json(
        base,
        "POST",
        "/catches",
        {
            "species": "Live Concurrency Test Vanjaram",
            "grade": "Export Grade",
            "available_kg": 20,
            "rate_per_kg": 900,
            "landing_center": "Kasimedu Test Dock",
        },
        token=m_tok,
    )
    assert st_lot == 201, f"Create test lot failed: {st_lot} {lot_res}"
    lot_id = lot_res["item"]["catch_id"]
    m_date = lot_res["item"]["market_date"]

    def race(_i):
        return http_json(
            base,
            "POST",
            "/orders",
            {"catch_id": lot_id, "market_date": m_date, "crates": 1, "weight_kg": 20},
            token=b_tok,
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(race, range(8)))

    codes = [r[0] for r in results]
    assert codes.count(201) == 1 and codes.count(409) == 7, f"Unexpected concurrency codes: {codes}"
    winner_order = next(r[1]["order"] for r in results if r[0] == 201)
    print(f"5. Live DynamoDB Concurrency Race (8 threads) -> 1x 201, 7x 409 Conflict (winner: {winner_order['order_id']})")

    # Cancel winning order -> verify atomic stock restore -> close test lot
    st_can, _ = http_json(
        base, "PUT", f"/orders/{winner_order['order_id']}/status", {"status": "CANCELLED"}, token=m_tok
    )
    assert st_can == 200
    st_chk, chk_res = http_json(base, "GET", f"/catches/{lot_id}?date={m_date}")
    assert st_chk == 200 and chk_res["item"]["available_kg"] == 20
    http_json(base, "DELETE", f"/catches/{lot_id}?date={m_date}", token=m_tok)
    print("6. Cancel order -> stock restored atomically to 20 kg & test lot closed")

    # S3 Presigned PDF Challan retrieval
    st_ch, ch_res = http_json(base, "GET", "/orders/ord-seed-001/challan", token=b_tok)
    assert st_ch == 200 and ch_res["storage_mode"] == "s3_presigned", f"Challan failed: {st_ch} {ch_res}"
    with urllib.request.urlopen(ch_res["presigned_url"], timeout=15) as pdf_resp:
        pdf_bytes = pdf_resp.read()
    assert pdf_bytes.startswith(b"%PDF-1.4"), "Downloaded S3 object is not a valid PDF"
    print(f"7. S3 Delivery Challan PDF via Presigned URL -> verified {len(pdf_bytes)} bytes (%PDF-1.4)")

    # CSV Report Export via S3 Presigned URL
    st_exp, exp_res = http_json(base, "GET", "/reports/export", token=m_tok)
    assert st_exp == 200 and exp_res["storage_mode"] == "s3_presigned"
    with urllib.request.urlopen(exp_res["presigned_url"], timeout=15) as csv_resp:
        csv_text = csv_resp.read().decode("utf-8")
    assert "KADALTRADE DAILY CATCH & SALES LEDGER" in csv_text
    print("8. S3 Daily CSV Ledger Export via Presigned URL -> verified")

    # Kadal Market Assistant
    st_ast, ast_res = http_json(
        base, "POST", "/assistant/query", {"question": "What is today's morning revenue?"}, token=m_tok
    )
    assert st_ast == 200 and "INR" in ast_res["answer"]
    print("9. Kadal Market Assistant -> 200 OK")
    print("ALL LIVE AWS VERIFICATION CHECKS PASSED!")


if __name__ == "__main__":
    main()
