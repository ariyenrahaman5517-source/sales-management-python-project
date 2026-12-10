"""Database abstraction supporting Supabase PostgREST and local fallback storage."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from api.analytics import normalize_sale_record
from api.auth import hash_password


def _default_seed_sales() -> list[dict[str, Any]]:
    """Initial store sales records stored as a Python list of dictionaries."""
    return [
        {
            "id": 1,
            "product_name": "Wireless Barcode Scanner",
            "category": "Electronics",
            "quantity": 6,
            "unit_price": 2499.00,
            "total_amount": 14994.00,
            "customer_name": "Apex Retail Mart",
            "sale_date": "2026-12-01",
            "created_by": "admin@store.com",
            "created_at": "2026-12-01T10:15:00Z",
        },
        {
            "id": 2,
            "product_name": "Thermal Receipt Roll (Pack of 10)",
            "category": "Stationery",
            "quantity": 18,
            "unit_price": 320.00,
            "total_amount": 5760.00,
            "customer_name": "Green Basket Grocers",
            "sale_date": "2026-12-02",
            "created_by": "admin@store.com",
            "created_at": "2026-12-02T11:30:00Z",
        },
        {
            "id": 3,
            "product_name": "POS Cash Drawer",
            "category": "Hardware",
            "quantity": 4,
            "unit_price": 3850.00,
            "total_amount": 15400.00,
            "customer_name": "Metro Pharmacy",
            "sale_date": "2026-12-04",
            "created_by": "admin@store.com",
            "created_at": "2026-12-04T14:20:00Z",
        },
        {
            "id": 4,
            "product_name": "USB-C Billing Cable",
            "category": "Accessories",
            "quantity": 3,
            "unit_price": 299.00,
            "total_amount": 897.00,
            "customer_name": "Walk-in Customer",
            "sale_date": "2026-12-06",
            "created_by": "admin@store.com",
            "created_at": "2026-12-06T16:45:00Z",
        },
        {
            "id": 5,
            "product_name": "Thermal Receipt Roll (Pack of 10)",
            "category": "Stationery",
            "quantity": 12,
            "unit_price": 320.00,
            "total_amount": 3840.00,
            "customer_name": "City Book House",
            "sale_date": "2026-12-08",
            "created_by": "admin@store.com",
            "created_at": "2026-12-08T09:50:00Z",
        },
    ]


def _default_seed_users() -> list[dict[str, Any]]:
    """Initial demo store administrator account."""
    return [
        {
            "id": "00000000-0000-0000-0000-000000000001",
            "full_name": "Sheikh Ariyen Rahaman",
            "email": "admin@store.com",
            "password_hash": hash_password("Store@123"),
            "role": "admin",
            "created_at": "2026-12-01T09:00:00Z",
        }
    ]


class StoreDatabase:
    """Data access layer using Supabase REST API when configured, or local JSON fallback."""

    def __init__(self, data_file: str | Path | None = None) -> None:
        self.supabase_url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
        self.supabase_key = (
            os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
            or os.environ.get("SUPABASE_KEY")
            or os.environ.get("SUPABASE_ANON_KEY")
            or ""
        )
        default_path = Path(os.environ.get("LOCAL_DATA_FILE", "/tmp/store_management_data.json"))
        self.data_file = Path(data_file) if data_file else default_path

    @property
    def is_supabase_configured(self) -> bool:
        """Return True when both Supabase URL and API key are configured."""
        return bool(self.supabase_url and self.supabase_key)

    @property
    def mode(self) -> str:
        """Return active storage backend identifier."""
        return "supabase" if self.is_supabase_configured else "local_fallback"

    # ------------------------------------------------------------------
    # Supabase PostgREST helpers
    # ------------------------------------------------------------------
    def _supabase_request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        url = f"{self.supabase_url}/rest/v1/{path.lstrip('/')}"
        headers = {
            "apikey": self.supabase_key,
            "Authorization": f"Bearer {self.supabase_key}",
            "Content-Type": "application/json",
        }
        if extra_headers:
            headers.update(extra_headers)

        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Supabase API error ({exc.code}): {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Unable to reach Supabase: {exc.reason}") from exc

    # ------------------------------------------------------------------
    # Local fallback JSON store helpers
    # ------------------------------------------------------------------
    def _load_local_state(self) -> dict[str, list[dict[str, Any]]]:
        if not self.data_file.exists():
            state = {
                "users": _default_seed_users(),
                "sales_records": _default_seed_sales(),
            }
            self._save_local_state(state)
            return state

        with self.data_file.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        data.setdefault("users", _default_seed_users())
        data.setdefault("sales_records", [])
        return data

    def _save_local_state(self, state: dict[str, list[dict[str, Any]]]) -> None:
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        with self.data_file.open("w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=2)

    # ------------------------------------------------------------------
    # User operations
    # ------------------------------------------------------------------
    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        """Look up a user record by normalized lowercase email."""
        normalized_email = email.strip().lower()
        if self.is_supabase_configured:
            encoded = urllib.parse.quote(normalized_email, safe="")
            rows = self._supabase_request(
                "GET", f"users?email=eq.{encoded}&select=*&limit=1"
            )
            return rows[0] if rows else None

        state = self._load_local_state()
        for user in state["users"]:
            if user["email"].lower() == normalized_email:
                return user
        return None

    def create_user(
        self, full_name: str, email: str, password_hash: str, role: str = "staff"
    ) -> dict[str, Any]:
        """Insert and return a new user record."""
        normalized_email = email.strip().lower()
        now_iso = datetime.now(timezone.utc).isoformat()
        payload = {
            "full_name": full_name.strip(),
            "email": normalized_email,
            "password_hash": password_hash,
            "role": role,
        }

        if self.is_supabase_configured:
            rows = self._supabase_request(
                "POST",
                "users",
                payload=payload,
                extra_headers={"Prefer": "return=representation"},
            )
            return rows[0]

        state = self._load_local_state()
        if any(u["email"].lower() == normalized_email for u in state["users"]):
            raise ValueError("An account with this email already exists.")
        new_user = {
            "id": str(uuid.uuid4()),
            **payload,
            "created_at": now_iso,
        }
        state["users"].append(new_user)
        self._save_local_state(state)
        return new_user

    # ------------------------------------------------------------------
    # Sales record operations
    # ------------------------------------------------------------------
    def list_sales(
        self, search: str | None = None, category: str | None = None
    ) -> list[dict[str, Any]]:
        """Return sales records ordered newest first, optionally filtered."""
        if self.is_supabase_configured:
            rows = self._supabase_request(
                "GET", "sales_records?select=*&order=sale_date.desc,id.desc"
            )
            records = [normalize_sale_record(row) for row in (rows or [])]
        else:
            state = self._load_local_state()
            records = [normalize_sale_record(row) for row in state["sales_records"]]
            records.sort(
                key=lambda item: (item.get("sale_date", ""), int(item.get("id") or 0)),
                reverse=True,
            )

        if search:
            needle = search.strip().lower()
            records = [
                rec
                for rec in records
                if needle in rec["product_name"].lower()
                or needle in rec["customer_name"].lower()
                or needle in rec["category"].lower()
            ]
        if category and category.lower() != "all":
            cat_needle = category.strip().lower()
            records = [rec for rec in records if rec["category"].lower() == cat_needle]

        return records

    def create_sale(self, sale_data: dict[str, Any]) -> dict[str, Any]:
        """Store a new sale record and return the normalized record."""
        quantity = int(sale_data["quantity"])
        unit_price = round(float(sale_data["unit_price"]), 2)
        payload = {
            "product_name": str(sale_data["product_name"]).strip(),
            "category": str(sale_data.get("category") or "General").strip() or "General",
            "quantity": quantity,
            "unit_price": unit_price,
            "customer_name": str(sale_data.get("customer_name") or "Walk-in Customer").strip()
            or "Walk-in Customer",
            "sale_date": str(
                sale_data.get("sale_date") or datetime.now(timezone.utc).date().isoformat()
            ),
            "created_by": sale_data.get("created_by"),
        }

        if self.is_supabase_configured:
            rows = self._supabase_request(
                "POST",
                "sales_records",
                payload=payload,
                extra_headers={"Prefer": "return=representation"},
            )
            return normalize_sale_record(rows[0])

        state = self._load_local_state()
        existing_ids = [int(item.get("id") or 0) for item in state["sales_records"]]
        next_id = max(existing_ids, default=0) + 1
        new_record = normalize_sale_record(
            {
                "id": next_id,
                **payload,
                "total_amount": round(quantity * unit_price, 2),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        state["sales_records"].append(new_record)
        self._save_local_state(state)
        return new_record

    def delete_sale(self, sale_id: int) -> bool:
        """Delete a sale record by ID; returns True if deleted."""
        if self.is_supabase_configured:
            rows = self._supabase_request(
                "DELETE",
                f"sales_records?id=eq.{int(sale_id)}",
                extra_headers={"Prefer": "return=representation"},
            )
            return bool(rows)

        state = self._load_local_state()
        before = len(state["sales_records"])
        state["sales_records"] = [
            rec for rec in state["sales_records"] if int(rec.get("id") or 0) != int(sale_id)
        ]
        if len(state["sales_records"]) == before:
            return False
        self._save_local_state(state)
        return True
