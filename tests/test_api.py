"""Automated tests for Store Management System backend API and analytics."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.analytics import (
    build_sales_analytics,
    calculate_total_revenue,
    find_best_selling_product,
    find_highest_sale,
    find_lowest_sale,
)
from api.index import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    data_file = tmp_path / "test_store.json"
    monkeypatch.setenv("LOCAL_DATA_FILE", str(data_file))
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_SECRET_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    monkeypatch.setenv("AUTH_SECRET", "test-secret-key")
    return TestClient(app)


def test_analytics_lists_and_dicts() -> None:
    sample_sales = [
        {"id": 1, "product_name": "Notebook", "category": "Stationery", "quantity": 5, "unit_price": 100.0},
        {"id": 2, "product_name": "Keyboard", "category": "Electronics", "quantity": 2, "unit_price": 1500.0},
        {"id": 3, "product_name": "Notebook", "category": "Stationery", "quantity": 10, "unit_price": 100.0},
        {"id": 4, "product_name": "Pen", "category": "Stationery", "quantity": 3, "unit_price": 20.0},
    ]

    assert calculate_total_revenue(sample_sales) == 4560.0
    highest = find_highest_sale(sample_sales)
    lowest = find_lowest_sale(sample_sales)
    best_seller = find_best_selling_product(sample_sales)

    assert highest is not None and highest["product_name"] == "Keyboard" and highest["total_amount"] == 3000.0
    assert lowest is not None and lowest["product_name"] == "Pen" and lowest["total_amount"] == 60.0
    assert best_seller is not None and best_seller["product_name"] == "Notebook" and best_seller["total_units"] == 15

    summary = build_sales_analytics(sample_sales)
    assert summary["total_transactions"] == 4
    assert summary["total_units_sold"] == 20
    assert "Stationery" in summary["category_breakdown"]


def test_analytics_empty_list() -> None:
    summary = build_sales_analytics([])
    assert summary["total_revenue"] == 0.0
    assert summary["highest_sale"] is None
    assert summary["lowest_sale"] is None
    assert summary["best_selling_product"] is None


def test_auth_and_sales_crud_flow(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["storage_mode"] == "local_fallback"

    info = client.get("/api/project-info")
    assert info.status_code == 200
    assert info.json()["university_roll_number"] == "27632425018"

    # Unauthenticated requests should be rejected
    assert client.get("/api/sales").status_code == 401

    # Register a new user
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test User",
            "email": "tester@store.com",
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Duplicate email returns 409
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test User",
            "email": "tester@store.com",
            "password": "Password123!",
        },
    )
    assert dup.status_code == 409

    # Verify /api/auth/me
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "tester@store.com"

    # Login with seeded demo user and check bad password
    demo_login = client.post(
        "/api/auth/login",
        json={"email": "admin@store.com", "password": "Store@123"},
    )
    assert demo_login.status_code == 200

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "admin@store.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Create a new sale record
    created = client.post(
        "/api/sales",
        headers=headers,
        json={
            "product_name": "Smart Receipt Printer",
            "category": "Hardware",
            "quantity": 2,
            "unit_price": 4500.0,
            "customer_name": "Sunrise Mart",
            "sale_date": "2026-12-10",
        },
    )
    assert created.status_code == 201
    sale = created.json()["sale"]
    assert sale["total_amount"] == 9000.0

    # Filter sales by search & category
    filtered = client.get("/api/sales?search=Sunrise&category=Hardware", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json()["count"] == 1

    # Check analytics
    analytics_res = client.get("/api/analytics", headers=headers)
    assert analytics_res.status_code == 200
    analytics = analytics_res.json()["analytics"]
    assert analytics["total_transactions"] == 6
    assert analytics["total_revenue"] > 0

    # Delete created sale
    deleted = client.delete(f"/api/sales/{sale['id']}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_frontend_static_pages_served(client: TestClient) -> None:
    assert client.get("/").status_code == 200
    assert client.get("/login.html").status_code == 200
    assert client.get("/styles.css").status_code == 200
    assert client.get("/app.js").status_code == 200
    assert client.get("/auth.js").status_code == 200


def test_docs_pdfs_served(client: TestClient) -> None:
    report = client.get("/docs/Store_Management_System_Mini_Project_Report.pdf")
    assert report.status_code == 200
    assert report.headers["content-type"].startswith("application/pdf")

    backend_pdf = client.get("/docs/Store_Management_System_Backend_Code.pdf")
    assert backend_pdf.status_code == 200
    assert backend_pdf.headers["content-type"].startswith("application/pdf")

    assert client.get("/docs/unknown.pdf").status_code == 404
