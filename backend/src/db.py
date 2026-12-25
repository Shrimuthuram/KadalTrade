"""DynamoDB single-table data access layer for KadalTradeData.

Supports both live Amazon DynamoDB and an exact thread-safe in-memory
table emulator for offline local development and pytest concurrency tests.
Zero table Scan operations are used anywhere; all queries use PK/SK, GSI1, or GSI2.
"""

from __future__ import annotations

import base64
import copy
import json
import os
import threading
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

import boto3
from botocore.exceptions import ClientError

from config import AWS_REGION, DB_BACKEND, TABLE_NAME, now_ist_iso


class ConflictError(Exception):
    """Raised when an atomic DynamoDB ConditionExpression fails (HTTP 409)."""


class NotFoundError(Exception):
    """Raised when a requested record does not exist (HTTP 404)."""


def serialize_item(obj: Any) -> Any:
    """Convert DynamoDB Decimals cleanly to JSON-friendly floats/ints."""
    if isinstance(obj, list):
        return [serialize_item(v) for v in obj]
    if isinstance(obj, dict):
        return {k: serialize_item(v) for k, v in obj.items()}
    if isinstance(obj, Decimal):
        if obj == obj.to_integral_value():
            return int(obj)
        return float(obj)
    return obj


def encode_cursor(last_key: Optional[Dict[str, Any]]) -> Optional[str]:
    if not last_key:
        return None
    raw = json.dumps(serialize_item(last_key), separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: Optional[str]) -> Optional[Dict[str, Any]]:
    if not cursor:
        return None
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


class MemoryKadalStore:
    """Thread-safe in-memory single-table emulator matching DynamoDB semantics."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._items: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def put_item(self, item: Dict[str, Any], condition_absent: bool = False) -> None:
        key = (item["PK"], item["SK"])
        with self._lock:
            if condition_absent and key in self._items:
                raise ConflictError("Item already exists")
            self._items[key] = copy.deepcopy(item)

    def get_item(self, pk: str, sk: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = self._items.get((pk, sk))
            return copy.deepcopy(item) if item else None

    def query(
        self,
        *,
        pk: str,
        sk_prefix: Optional[str] = None,
        index_name: Optional[str] = None,
        limit: int = 50,
        cursor: Optional[str] = None,
        scan_forward: bool = True,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        pk_attr = "PK" if not index_name else f"{index_name}PK"
        sk_attr = "SK" if not index_name else f"{index_name}SK"
        with self._lock:
            matched = []
            for item in self._items.values():
                if item.get(pk_attr) != pk:
                    continue
                sk_val = item.get(sk_attr, "")
                if sk_prefix and not str(sk_val).startswith(sk_prefix):
                    continue
                matched.append(copy.deepcopy(item))

        matched.sort(key=lambda x: str(x.get(sk_attr, "")), reverse=not scan_forward)
        start_idx = 0
        start_key = decode_cursor(cursor)
        if start_key:
            for idx, it in enumerate(matched):
                if it.get("PK") == start_key.get("PK") and it.get("SK") == start_key.get("SK"):
                    start_idx = idx + 1
                    break

        page = matched[start_idx : start_idx + limit]
        next_cursor = None
        if start_idx + limit < len(matched) and page:
            last = page[-1]
            next_cursor = encode_cursor({"PK": last["PK"], "SK": last["SK"]})
        return page, next_cursor

    def update_item_fields(self, pk: str, sk: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            item = self._items.get((pk, sk))
            if not item:
                raise NotFoundError("Record not found")
            for k, v in updates.items():
                item[k] = copy.deepcopy(v)
            return copy.deepcopy(item)

    def deduct_catch_stock(self, market_date: str, catch_id: str, qty_kg: Decimal) -> Dict[str, Any]:
        key = (f"MARKET#{market_date}", f"CATCH#{catch_id}")
        with self._lock:
            item = self._items.get(key)
            if not item:
                raise NotFoundError("Catch lot not found")
            if item.get("lot_status") != "OPEN":
                raise ConflictError("Catch lot is closed — ordering is unavailable")
            avail = Decimal(str(item.get("available_kg", "0")))
            if avail < qty_kg:
                raise ConflictError("Insufficient stock remaining — another buyer just locked this catch")
            item["available_kg"] = avail - qty_kg
            item["sold_kg"] = Decimal(str(item.get("sold_kg", "0"))) + qty_kg
            item["updated_at"] = now_ist_iso()
            return copy.deepcopy(item)

    def restore_catch_stock(self, market_date: str, catch_id: str, qty_kg: Decimal) -> Dict[str, Any]:
        key = (f"MARKET#{market_date}", f"CATCH#{catch_id}")
        with self._lock:
            item = self._items.get(key)
            if not item:
                raise NotFoundError("Catch lot not found")
            avail = Decimal(str(item.get("available_kg", "0")))
            sold = Decimal(str(item.get("sold_kg", "0")))
            item["available_kg"] = avail + qty_kg
            item["sold_kg"] = max(Decimal("0"), sold - qty_kg)
            item["updated_at"] = now_ist_iso()
            return copy.deepcopy(item)

    def update_order_status_atomic(
        self, order_id: str, new_status: str, allowed_from: Tuple[str, ...], updated_by: str
    ) -> Dict[str, Any]:
        key = (f"ORDER#{order_id}", "METADATA")
        with self._lock:
            item = self._items.get(key)
            if not item:
                raise NotFoundError("Order not found")
            current = item.get("status")
            if current not in allowed_from:
                raise ConflictError(f"Cannot transition order from {current} to {new_status}")
            item["status"] = new_status
            item["updated_at"] = now_ist_iso()
            item["updated_by"] = updated_by
            return copy.deepcopy(item)


class DynamoKadalStore:
    """Production Amazon DynamoDB single-table store."""

    def __init__(self, table_name: Optional[str] = None, region_name: Optional[str] = None) -> None:
        self.table_name = table_name or os.environ.get("TABLE_NAME", TABLE_NAME)
        self.region_name = region_name or os.environ.get("AWS_REGION", AWS_REGION)
        self._resource = boto3.resource("dynamodb", region_name=self.region_name)
        self._table = self._resource.Table(self.table_name)

    def put_item(self, item: Dict[str, Any], condition_absent: bool = False) -> None:
        kwargs: Dict[str, Any] = {"Item": item}
        if condition_absent:
            kwargs["ConditionExpression"] = "attribute_not_exists(PK)"
        try:
            self._table.put_item(**kwargs)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ConflictError("Item already exists") from exc
            raise

    def get_item(self, pk: str, sk: str) -> Optional[Dict[str, Any]]:
        res = self._table.get_item(Key={"PK": pk, "SK": sk})
        return res.get("Item")

    def query(
        self,
        *,
        pk: str,
        sk_prefix: Optional[str] = None,
        index_name: Optional[str] = None,
        limit: int = 50,
        cursor: Optional[str] = None,
        scan_forward: bool = True,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        from boto3.dynamodb.conditions import Key

        pk_attr = "PK" if not index_name else f"{index_name}PK"
        sk_attr = "SK" if not index_name else f"{index_name}SK"
        kce = Key(pk_attr).eq(pk)
        if sk_prefix:
            kce = kce & Key(sk_attr).begins_with(sk_prefix)

        kwargs: Dict[str, Any] = {
            "KeyConditionExpression": kce,
            "Limit": limit,
            "ScanIndexForward": scan_forward,
        }
        if index_name:
            kwargs["IndexName"] = index_name
        esk = decode_cursor(cursor)
        if esk:
            kwargs["ExclusiveStartKey"] = esk

        res = self._table.query(**kwargs)
        return res.get("Items", []), encode_cursor(res.get("LastEvaluatedKey"))

    def update_item_fields(self, pk: str, sk: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        names: Dict[str, str] = {}
        values: Dict[str, Any] = {}
        sets: List[str] = []
        for idx, (k, v) in enumerate(updates.items()):
            nk = f"#k{idx}"
            vk = f":v{idx}"
            names[nk] = k
            values[vk] = v
            sets.append(f"{nk} = {vk}")
        try:
            res = self._table.update_item(
                Key={"PK": pk, "SK": sk},
                UpdateExpression="SET " + ", ".join(sets),
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=values,
                ConditionExpression="attribute_exists(PK)",
                ReturnValues="ALL_NEW",
            )
            return res["Attributes"]
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise NotFoundError("Record not found") from exc
            raise

    def deduct_catch_stock(self, market_date: str, catch_id: str, qty_kg: Decimal) -> Dict[str, Any]:
        try:
            res = self._table.update_item(
                Key={"PK": f"MARKET#{market_date}", "SK": f"CATCH#{catch_id}"},
                UpdateExpression="SET available_kg = available_kg - :qty, sold_kg = sold_kg + :qty, updated_at = :now",
                ConditionExpression="available_kg >= :qty AND lot_status = :open",
                ExpressionAttributeValues={
                    ":qty": qty_kg,
                    ":open": "OPEN",
                    ":now": now_ist_iso(),
                },
                ReturnValues="ALL_NEW",
            )
            return res["Attributes"]
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ConflictError("Insufficient stock remaining — another buyer just locked this catch") from exc
            raise

    def restore_catch_stock(self, market_date: str, catch_id: str, qty_kg: Decimal) -> Dict[str, Any]:
        try:
            res = self._table.update_item(
                Key={"PK": f"MARKET#{market_date}", "SK": f"CATCH#{catch_id}"},
                UpdateExpression="SET available_kg = available_kg + :qty, sold_kg = sold_kg - :qty, updated_at = :now",
                ConditionExpression="attribute_exists(PK) AND sold_kg >= :qty",
                ExpressionAttributeValues={
                    ":qty": qty_kg,
                    ":now": now_ist_iso(),
                },
                ReturnValues="ALL_NEW",
            )
            return res["Attributes"]
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ConflictError("Unable to restore stock cleanly") from exc
            raise

    def update_order_status_atomic(
        self, order_id: str, new_status: str, allowed_from: Tuple[str, ...], updated_by: str
    ) -> Dict[str, Any]:
        placeholders = {f":s{i}": s for i, s in enumerate(allowed_from)}
        cond = "attribute_exists(PK) AND #st IN (" + ", ".join(placeholders.keys()) + ")"
        try:
            res = self._table.update_item(
                Key={"PK": f"ORDER#{order_id}", "SK": "METADATA"},
                UpdateExpression="SET #st = :new_st, updated_at = :now, updated_by = :by",
                ConditionExpression=cond,
                ExpressionAttributeNames={"#st": "status"},
                ExpressionAttributeValues={
                    ":new_st": new_status,
                    ":now": now_ist_iso(),
                    ":by": updated_by,
                    **placeholders,
                },
                ReturnValues="ALL_NEW",
            )
            return res["Attributes"]
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                existing = self.get_item(f"ORDER#{order_id}", "METADATA")
                if not existing:
                    raise NotFoundError("Order not found") from exc
                raise ConflictError(
                    f"Cannot transition order from {existing.get('status')} to {new_status}"
                ) from exc
            raise


_MEMORY_SINGLETON = MemoryKadalStore()


def get_store():
    """Return configured store implementation (DynamoDB or thread-safe MemoryKadalStore)."""
    backend = os.environ.get("DB_BACKEND", DB_BACKEND).lower()
    if backend == "memory":
        return _MEMORY_SINGLETON
    return DynamoKadalStore()
