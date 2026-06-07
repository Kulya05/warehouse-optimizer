"""Transform raw warehouse tables into a compact operational summary."""

from __future__ import annotations

from typing import Any

import pandas as pd


def _records(dataframe: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a DataFrame to JSON-friendly records."""
    if dataframe.empty:
        return []

    cleaned = dataframe.copy()
    for column in cleaned.columns:
        if pd.api.types.is_datetime64_any_dtype(cleaned[column]):
            cleaned[column] = cleaned[column].dt.strftime("%Y-%m-%d %H:%M")

    return cleaned.fillna("").to_dict(orient="records")


def _limited_records(dataframe: pd.DataFrame, limit: int) -> list[dict[str, Any]]:
    """Return only the first records that are useful for a compact briefing."""
    return _records(dataframe.head(limit))


def _as_number(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0)


def _status_equals(dataframe: pd.DataFrame, expected: str) -> pd.Series:
    if "status" not in dataframe:
        return pd.Series(False, index=dataframe.index)
    return dataframe["status"].astype(str).str.lower().str.strip() == expected


def _date_column(dataframe: pd.DataFrame, column_name: str) -> pd.Series:
    if column_name not in dataframe:
        return pd.Series(pd.NaT, index=dataframe.index)
    return pd.to_datetime(dataframe[column_name], errors="coerce")


def build_operational_summary(
    tables: dict[str, pd.DataFrame],
    record_limit: int = 10,
) -> dict[str, Any]:
    """Find critical issues and high-level metrics before calling the LLM."""
    inventory = tables.get("inventory", pd.DataFrame())
    shipments = tables.get("shipments", pd.DataFrame())
    receipts = tables.get("receipts", pd.DataFrame())
    incidents = tables.get("incidents", pd.DataFrame())

    summary: dict[str, Any] = {
        "missing_sources": [
            name for name, dataframe in tables.items() if dataframe.empty
        ],
        "critical_stock": [],
        "negative_stock": [],
        "delayed_shipments": [],
        "late_receipts": [],
        "high_open_incidents": [],
        "pending_shipments": [],
        "issue_counts": {},
        "metrics": {},
    }

    if not inventory.empty and {"quantity", "min_stock"}.issubset(inventory.columns):
        inventory = inventory.copy()
        inventory["quantity"] = _as_number(inventory["quantity"])
        inventory["min_stock"] = _as_number(inventory["min_stock"])
        critical_stock = inventory[inventory["quantity"] < inventory["min_stock"]]
        negative_stock = inventory[inventory["quantity"] < 0]
        summary["critical_stock"] = _limited_records(critical_stock, record_limit)
        summary["negative_stock"] = _limited_records(negative_stock, record_limit)
        summary["issue_counts"]["critical_stock"] = int(len(critical_stock))
        summary["issue_counts"]["negative_stock"] = int(len(negative_stock))

    if not shipments.empty:
        shipments = shipments.copy()
        if "quantity" in shipments:
            shipments["quantity"] = _as_number(shipments["quantity"])
        delayed_shipments = shipments[_status_equals(shipments, "delayed")]
        pending_shipments = shipments[_status_equals(shipments, "pending")]
        summary["delayed_shipments"] = _limited_records(delayed_shipments, record_limit)
        summary["pending_shipments"] = _limited_records(pending_shipments, record_limit)
        summary["issue_counts"]["delayed_shipments"] = int(len(delayed_shipments))
        summary["issue_counts"]["pending_shipments"] = int(len(pending_shipments))

    if not receipts.empty:
        receipts = receipts.copy()
        if "quantity" in receipts:
            receipts["quantity"] = _as_number(receipts["quantity"])
        actual_date = _date_column(receipts, "actual_date")
        expected_date = _date_column(receipts, "expected_date")
        late_receipts = receipts[actual_date > expected_date]
        summary["late_receipts"] = _limited_records(late_receipts, record_limit)
        summary["issue_counts"]["late_receipts"] = int(len(late_receipts))

    if not incidents.empty and {"status", "priority"}.issubset(incidents.columns):
        status_open = incidents["status"].astype(str).str.lower().str.strip() == "open"
        priority_high = (
            incidents["priority"].astype(str).str.lower().str.strip() == "high"
        )
        high_open_incidents = incidents[status_open & priority_high]
        summary["high_open_incidents"] = _limited_records(
            high_open_incidents,
            record_limit,
        )
        summary["issue_counts"]["high_open_incidents"] = int(len(high_open_incidents))

    for issue_name in (
        "critical_stock",
        "negative_stock",
        "delayed_shipments",
        "pending_shipments",
        "late_receipts",
        "high_open_incidents",
    ):
        summary["issue_counts"].setdefault(issue_name, 0)

    summary["metrics"] = _calculate_metrics(shipments, receipts)
    return summary


def _calculate_metrics(
    shipments: pd.DataFrame,
    receipts: pd.DataFrame,
) -> dict[str, int]:
    shipped_quantity = 0
    received_quantity = 0
    delivered_shipments = 0
    pending_shipments = 0
    on_time_receipts = 0

    if not shipments.empty:
        delivered_mask = _status_equals(shipments, "delivered")
        if "quantity" in shipments:
            shipped_quantity = int(_as_number(shipments.loc[delivered_mask, "quantity"]).sum())
        delivered_shipments = int(delivered_mask.sum())
        pending_shipments = int(_status_equals(shipments, "pending").sum())

    if not receipts.empty:
        on_time_mask = _status_equals(receipts, "on_time")
        if "quantity" in receipts:
            received_quantity = int(_as_number(receipts.loc[on_time_mask, "quantity"]).sum())
        on_time_receipts = int(on_time_mask.sum())

    return {
        "shipment_rows": int(len(shipments)),
        "receipt_rows": int(len(receipts)),
        "delivered_shipments": delivered_shipments,
        "pending_shipments": pending_shipments,
        "on_time_receipts": on_time_receipts,
        "units_shipped": shipped_quantity,
        "units_received": received_quantity,
    }
