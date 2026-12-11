"""Database abstraction supporting Supabase (Service Role or Auth+RLS) and local fallback."""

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
    """Initial demo store administrator account for local fallback mode."""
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
    """Data access layer for Supabase (Service Role or Auth+RLS) and local fallback."""

    def __init__(self, data_file: str | Path | None = None) -> None:
        self.supabase_url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
        self.service_role_key = (
            os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
            or os.environ.get("SUPABASE_SECRET_KEY")
            or ""
        )
        self.anon_key = (
            os.environ.get("SUPABASE_ANON_KEY")
            or os.environ.get("SUPABASE_PUBLISHABLE_KEY")
            or os.environ.get("SUPABASE_KEY")
            or ""
        )
        self.supabase_key = self.service_role_key or self.anon_key
        default_path = Path(os.environ.get("LOCAL_DATA_FILE", "/tmp/store_management_data.json"))
        self.data_file = Path(data_file) if data_file else default_path

    @property
    def is_supabase_configured(self) -> bool:
        """Return True when Supabase URL and an API key are configured."""
        return bool(self.supabase_url and self.supabase_key)

    @property
    def uses_supabase_auth(self) -> bool:
        """Return True when using Supabase Auth + RLS with anon/publishable key."""
        return bool(self.supabase_url and self.anon_key and not self.service_role_key)

    @property
    def mode(self) -> str:
        """Return active storage backend identifier."""
        if not self.is_supabase_configured:
            return "local_fallback"
        return "supabase_auth" if self.uses_supabase_auth else "supabase_service"

    # ------------------------------------------------------------------
    # Supabase HTTP helpers
    # ------------------------------------------------------------------
    def _http_json(
        self,
        method: str,
        url: str,
        payload: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
        bearer_token: str | None = None,
    ) -> Any:
        headers = {
            "apikey": self.supabase_key,
            "Content-Type": "application/json",
        }
        if bearer_token:
            headers["Authorization"] = f"Bearer {bearer_token}"
        elif self.service_role_key:
            headers["Authorization"] = f"Bearer {self.service_role_key}"
        elif self.anon_key and not self.anon_key.startswith("sb_publishable_"):
            headers["Authorization"] = f"Bearer {self.anon_key}"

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
            try:
                parsed = json.loads(detail)
                msg = (
                    parsed.get("msg")
                    or parsed.get("error_description")
                    or parsed.get("message")
                    or detail
                )
            except json.JSONDecodeError:
                msg = detail
            raise RuntimeError(f"Supabase error ({exc.code}): {msg}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Unable to reach Supabase: {exc.reason}") from exc

    def _supabase_rest(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
        user_token: str | None = None,
    ) -> Any:
        url = f"{self.supabase_url}/rest/v1/{path.lstrip('/')}"
        return self._http_json(
            method,
            url,
            payload=payload,
            extra_headers=extra_headers,
            bearer_token=user_token,
        )

    # ------------------------------------------------------------------
    # Supabase Auth helpers (when using anon/publishable key + RLS)
    # ------------------------------------------------------------------
    def supabase_auth_signup(
        self, full_name: str, email: str, password: str
    ) -> dict[str, Any]:
        """Register a user via Supabase Auth (/auth/v1/signup)."""
        url = f"{self.supabase_url}/auth/v1/signup"
        return self._http_json(
            "POST",
            url,
            payload={
                "email": email.strip().lower(),
                "password": password,
                "data": {"full_name": full_name.strip()},
            },
        )

    def supabase_auth_login(self, email: str, password: str) -> dict[str, Any]:
        """Sign in a user via Supabase Auth (/auth/v1/token?grant_type=password)."""
        url = f"{self.supabase_url}/auth/v1/token?grant_type=password"
        return self._http_json(
            "POST",
            url,
            payload={"email": email.strip().lower(), "password": password},
        )

    def supabase_auth_get_user(self, access_token: str) -> dict[str, Any] | None:
        """Verify a Supabase Auth JWT via /auth/v1/user."""
        url = f"{self.supabase_url}/auth/v1/user"
        try:
            return self._http_json("GET", url, bearer_token=access_token)
        except RuntimeError:
            return None

    def supabase_auth_recover(
        self, email: str, redirect_to: str | None = None
    ) -> dict[str, Any] | None:
        """Send a Supabase Auth password recovery email (/auth/v1/recover)."""
        url = f"{self.supabase_url}/auth/v1/recover"
        if redirect_to:
            encoded = urllib.parse.quote(redirect_to, safe="")
            url = f"{url}?redirect_to={encoded}"
        return self._http_json(
            "POST",
            url,
            payload={"email": email.strip().lower()},
        )

    def supabase_auth_update_password(
        self, access_token: str, new_password: str
    ) -> dict[str, Any]:
        """Update authenticated user's password via Supabase Auth (PUT /auth/v1/user)."""
        url = f"{self.supabase_url}/auth/v1/user"
        return self._http_json(
            "PUT",
            url,
            payload={"password": new_password},
            bearer_token=access_token,
        )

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
    # User operations (Service Role & Local Fallback)
    # ------------------------------------------------------------------
    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        """Look up a user record by normalized lowercase email."""
        normalized_email = email.strip().lower()
        if self.is_supabase_configured and not self.uses_supabase_auth:
            encoded = urllib.parse.quote(normalized_email, safe="")
            rows = self._supabase_rest(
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

        if self.is_supabase_configured and not self.uses_supabase_auth:
            rows = self._supabase_rest(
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
        self,
        search: str | None = None,
        category: str | None = None,
        user_token: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return sales records ordered newest first, optionally filtered."""
        if self.is_supabase_configured:
            rows = self._supabase_rest(
                "GET",
                "sales_records?select=*&order=sale_date.desc,id.desc",
                user_token=user_token if self.uses_supabase_auth else None,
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

    def create_sale(
        self, sale_data: dict[str, Any], user_token: str | None = None
    ) -> dict[str, Any]:
        """Store a new sale record and return the normalized record."""
        quantity = int(sale_data["quantity"])
        unit_price = round(float(sale_data["unit_price"]), 2)
        payload: dict[str, Any] = {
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
        if sale_data.get("user_id"):
            payload["user_id"] = sale_data["user_id"]

        if self.is_supabase_configured:
            rows = self._supabase_rest(
                "POST",
                "sales_records",
                payload=payload,
                extra_headers={"Prefer": "return=representation"},
                user_token=user_token if self.uses_supabase_auth else None,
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

    def delete_sale(self, sale_id: int, user_token: str | None = None) -> bool:
        """Delete a sale record by ID; returns True if deleted."""
        if self.is_supabase_configured:
            rows = self._supabase_rest(
                "DELETE",
                f"sales_records?id=eq.{int(sale_id)}",
                extra_headers={"Prefer": "return=representation"},
                user_token=user_token if self.uses_supabase_auth else None,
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
