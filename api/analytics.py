"""Sales analytics utilities built with Python Lists and Dictionaries.

Project: Store Management System
Description: Store sales records, calculate total revenue, and identify
highest/lowest sales and best-selling products using Lists and Dictionaries.
"""

from __future__ import annotations

from typing import Any


def normalize_sale_record(record: dict[str, Any]) -> dict[str, Any]:
    """Return a normalized copy of a sale record dictionary with total_amount."""
    quantity = int(record.get("quantity", 0))
    unit_price = round(float(record.get("unit_price", 0.0)), 2)
    raw_total = record.get("total_amount")
    total_amount = (
        round(float(raw_total), 2)
        if raw_total is not None
        else round(quantity * unit_price, 2)
    )

    return {
        "id": record.get("id"),
        "product_name": str(record.get("product_name", "")).strip(),
        "category": str(record.get("category", "General")).strip() or "General",
        "quantity": quantity,
        "unit_price": unit_price,
        "total_amount": total_amount,
        "customer_name": str(record.get("customer_name", "Walk-in Customer")).strip()
        or "Walk-in Customer",
        "sale_date": str(record.get("sale_date", "")),
        "created_by": record.get("created_by"),
        "created_at": record.get("created_at"),
    }


def calculate_total_revenue(sales_records: list[dict[str, Any]]) -> float:
    """Calculate total revenue by iterating over a list of sale dictionaries."""
    total = 0.0
    for sale in sales_records:
        normalized = normalize_sale_record(sale)
        total += normalized["total_amount"]
    return round(total, 2)


def find_highest_sale(sales_records: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Identify the single highest-value sale record from a list of sales."""
    if not sales_records:
        return None
    normalized_list = [normalize_sale_record(sale) for sale in sales_records]
    return max(normalized_list, key=lambda item: item["total_amount"])


def find_lowest_sale(sales_records: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Identify the single lowest-value sale record from a list of sales."""
    if not sales_records:
        return None
    normalized_list = [normalize_sale_record(sale) for sale in sales_records]
    return min(normalized_list, key=lambda item: item["total_amount"])


def build_product_breakdown(sales_records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate units sold and revenue per product using a dictionary."""
    product_map: dict[str, dict[str, Any]] = {}

    for sale in sales_records:
        record = normalize_sale_record(sale)
        product_name = record["product_name"]
        if not product_name:
            continue

        if product_name not in product_map:
            product_map[product_name] = {
                "product_name": product_name,
                "category": record["category"],
                "total_units": 0,
                "total_revenue": 0.0,
                "transactions": 0,
            }

        entry = product_map[product_name]
        entry["total_units"] += record["quantity"]
        entry["total_revenue"] = round(entry["total_revenue"] + record["total_amount"], 2)
        entry["transactions"] += 1

    breakdown = list(product_map.values())
    breakdown.sort(key=lambda item: (item["total_units"], item["total_revenue"]), reverse=True)
    return breakdown


def find_best_selling_product(sales_records: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Identify the best-selling product (by total units sold, then revenue)."""
    breakdown = build_product_breakdown(sales_records)
    if not breakdown:
        return None
    return breakdown[0]


def build_category_breakdown(sales_records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Summarize total revenue and units per category in a dictionary."""
    categories: dict[str, dict[str, Any]] = {}
    for sale in sales_records:
        record = normalize_sale_record(sale)
        category = record["category"]
        if category not in categories:
            categories[category] = {
                "category": category,
                "total_units": 0,
                "total_revenue": 0.0,
                "transactions": 0,
            }
        categories[category]["total_units"] += record["quantity"]
        categories[category]["total_revenue"] = round(
            categories[category]["total_revenue"] + record["total_amount"], 2
        )
        categories[category]["transactions"] += 1
    return categories


def build_sales_analytics(sales_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute complete store sales analytics using Python Lists and Dictionaries."""
    normalized_records: list[dict[str, Any]] = [
        normalize_sale_record(record) for record in sales_records
    ]
    total_revenue = calculate_total_revenue(normalized_records)
    total_units = sum(record["quantity"] for record in normalized_records)
    total_transactions = len(normalized_records)
    average_sale = round(total_revenue / total_transactions, 2) if total_transactions else 0.0

    product_breakdown = build_product_breakdown(normalized_records)
    category_breakdown = build_category_breakdown(normalized_records)

    return {
        "total_revenue": total_revenue,
        "total_units_sold": total_units,
        "total_transactions": total_transactions,
        "average_sale_value": average_sale,
        "highest_sale": find_highest_sale(normalized_records),
        "lowest_sale": find_lowest_sale(normalized_records),
        "best_selling_product": product_breakdown[0] if product_breakdown else None,
        "product_breakdown": product_breakdown,
        "category_breakdown": category_breakdown,
    }
