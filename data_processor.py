"""Transform raw warehouse tables into a compact operational summary."""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

from column_detector import build_column_map, normalize_label


STATUS_ALIASES = {
    "delivered": {"delivered", "complete", "completed", "done", "deliveredok", "dostarczone"},
    "pending": {"pending", "open", "waiting", "planned", "oczekuje", "wtrakcie"},
    "delayed": {"delayed", "late", "blocked", "opoznione", "opóźnione", "затримано"},
    "on_time": {"ontime", "on_time", "intime", "ok", "wczasie", "terminowo"},
    "open": {"open", "active", "new", "otwarte", "відкрито"},
    "high": {"high", "critical", "urgent", "wysoki", "krytyczny", "високий"},
}


def _clean_records(dataframe: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a DataFrame to JSON-friendly records."""
    if dataframe.empty:
        return []

    cleaned = dataframe.copy()
    for column in cleaned.columns:
        if pd.api.types.is_datetime64_any_dtype(cleaned[column]):
            cleaned[column] = cleaned[column].dt.strftime("%Y-%m-%d %H:%M")

    return cleaned.fillna("").to_dict(orient="records")


def _canonical_records(
    dataframe: pd.DataFrame,
    column_map: dict[str, str],
    fields: Iterable[str],
    limit: int,
) -> list[dict[str, Any]]:
    """Return compact records with canonical field names expected by reports."""
    if dataframe.empty:
        return []

    selected_columns: list[str] = []
    output_fields: list[str] = []
    for field in fields:
        if field in column_map:
            selected_columns.append(column_map[field])
            output_fields.append(field)
        elif field in dataframe.columns:
            selected_columns.append(field)
            output_fields.append(field)

    if not selected_columns:
        return _clean_records(dataframe.head(limit))

    renamed = dataframe.head(limit)[selected_columns].copy()
    renamed.columns = output_fields
    return _clean_records(renamed)


def _as_number(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0)


def _status_mask(dataframe: pd.DataFrame, status_column: str | None, status_name: str) -> pd.Series:
    if status_column is None:
        return pd.Series(False, index=dataframe.index)

    accepted = STATUS_ALIASES.get(status_name, {status_name})
    normalized = dataframe[status_column].astype(str).map(normalize_label)
    return normalized.isin(accepted)


def _date_series(dataframe: pd.DataFrame, column_name: str | None) -> pd.Series:
    if column_name is None:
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
        "column_maps": {
            name: build_column_map(dataframe)
            for name, dataframe in tables.items()
            if not dataframe.empty
        },
        "critical_stock": [],
        "negative_stock": [],
        "delayed_shipments": [],
        "late_receipts": [],
        "high_open_incidents": [],
        "pending_shipments": [],
        "issue_counts": {},
        "metrics": {},
    }

    inventory_map = build_column_map(inventory) if not inventory.empty else {}
    quantity_col = inventory_map.get("quantity")
    min_stock_col = inventory_map.get("min_stock")
    if not inventory.empty and quantity_col:
        inventory = inventory.copy()
        inventory[quantity_col] = _as_number(inventory[quantity_col])
        negative_stock = inventory[inventory[quantity_col] < 0]
        summary["negative_stock"] = _canonical_records(
            negative_stock,
            inventory_map,
            ("_source_file", "_source_row", "article_id", "description", "quantity", "min_stock", "location"),
            record_limit,
        )
        summary["issue_counts"]["negative_stock"] = int(len(negative_stock))

        if min_stock_col:
            inventory[min_stock_col] = _as_number(inventory[min_stock_col])
            critical_stock = inventory[
                (inventory[quantity_col] >= 0)
                & (inventory[quantity_col] < inventory[min_stock_col])
            ]
            summary["critical_stock"] = _canonical_records(
                critical_stock,
                inventory_map,
                ("_source_file", "_source_row", "article_id", "description", "quantity", "min_stock", "location"),
                record_limit,
            )
            summary["issue_counts"]["critical_stock"] = int(len(critical_stock))

    shipment_map = build_column_map(shipments) if not shipments.empty else {}
    shipment_status_col = shipment_map.get("status")
    if not shipments.empty:
        shipments = shipments.copy()
        quantity_col = shipment_map.get("quantity")
        if quantity_col:
            shipments[quantity_col] = _as_number(shipments[quantity_col])

        delayed_shipments = shipments[_status_mask(shipments, shipment_status_col, "delayed")]
        pending_shipments = shipments[_status_mask(shipments, shipment_status_col, "pending")]
        shipment_fields = (
            "_source_file", "_source_row", "shipment_id", "destination", "article_id",
            "quantity", "status", "departure_time"
        )
        summary["delayed_shipments"] = _canonical_records(
            delayed_shipments, shipment_map, shipment_fields, record_limit
        )
        summary["pending_shipments"] = _canonical_records(
            pending_shipments, shipment_map, shipment_fields, record_limit
        )
        summary["issue_counts"]["delayed_shipments"] = int(len(delayed_shipments))
        summary["issue_counts"]["pending_shipments"] = int(len(pending_shipments))

    receipt_map = build_column_map(receipts) if not receipts.empty else {}
    if not receipts.empty:
        receipts = receipts.copy()
        quantity_col = receipt_map.get("quantity")
        if quantity_col:
            receipts[quantity_col] = _as_number(receipts[quantity_col])

        actual_date = _date_series(receipts, receipt_map.get("actual_date"))
        expected_date = _date_series(receipts, receipt_map.get("expected_date"))
        late_receipts = receipts[actual_date > expected_date]
        summary["late_receipts"] = _canonical_records(
            late_receipts,
            receipt_map,
            (
                "_source_file", "_source_row", "receipt_id", "supplier", "article_id",
                "quantity", "expected_date", "actual_date", "status"
            ),
            record_limit,
        )
        summary["issue_counts"]["late_receipts"] = int(len(late_receipts))

    incident_map = build_column_map(incidents) if not incidents.empty else {}
    if not incidents.empty:
        status_col = incident_map.get("status")
        priority_col = incident_map.get("priority")
        open_mask = _status_mask(incidents, status_col, "open")
        high_mask = _status_mask(incidents, priority_col, "high")
        high_open_incidents = incidents[open_mask & high_mask]
        summary["high_open_incidents"] = _canonical_records(
            high_open_incidents,
            incident_map,
            ("_source_file", "_source_row", "incident_id", "type", "description", "priority", "status", "location"),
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

    summary["metrics"] = _calculate_metrics(shipments, shipment_map, receipts, receipt_map)
    return summary


def build_issue_records(tables: dict[str, pd.DataFrame]) -> list[dict[str, Any]]:
    """Build a full deterministic issue list with source location and action."""
    issues: list[dict[str, Any]] = []

    inventory = tables.get("inventory", pd.DataFrame())
    inventory_map = build_column_map(inventory) if not inventory.empty else {}
    quantity_col = inventory_map.get("quantity")
    min_stock_col = inventory_map.get("min_stock")
    if not inventory.empty and quantity_col:
        inventory = inventory.copy()
        inventory[quantity_col] = _as_number(inventory[quantity_col])
        if min_stock_col:
            inventory[min_stock_col] = _as_number(inventory[min_stock_col])

        for _, row in inventory[inventory[quantity_col] < 0].iterrows():
            article = _field_value(row, inventory_map, "article_id")
            issues.append(
                _issue_record(
                    issue_type="negative_stock",
                    severity="critical",
                    dataset="inventory",
                    row=row,
                    column_map=inventory_map,
                    entity_id=article,
                    message=(
                        f"Article {article} has negative stock "
                        f"({_field_value(row, inventory_map, 'quantity')} units)."
                    ),
                    recommended_action=(
                        f"Verify stock movements and data entry for article {article}."
                    ),
                )
            )

        if min_stock_col:
            low_stock = inventory[
                (inventory[quantity_col] >= 0)
                & (inventory[quantity_col] < inventory[min_stock_col])
            ]
            for _, row in low_stock.iterrows():
                article = _field_value(row, inventory_map, "article_id")
                issues.append(
                    _issue_record(
                        issue_type="critical_stock",
                        severity="high",
                        dataset="inventory",
                        row=row,
                        column_map=inventory_map,
                        entity_id=article,
                        message=(
                            f"Article {article} is below minimum stock "
                            f"({_field_value(row, inventory_map, 'quantity')} < "
                            f"{_field_value(row, inventory_map, 'min_stock')})."
                        ),
                        recommended_action=(
                            f"Create or review replenishment order for article {article}."
                        ),
                    )
                )

    shipments = tables.get("shipments", pd.DataFrame())
    shipment_map = build_column_map(shipments) if not shipments.empty else {}
    shipment_status_col = shipment_map.get("status")
    if not shipments.empty:
        delayed = shipments[_status_mask(shipments, shipment_status_col, "delayed")]
        for _, row in delayed.iterrows():
            shipment_id = _field_value(row, shipment_map, "shipment_id")
            destination = _field_value(row, shipment_map, "destination")
            issues.append(
                _issue_record(
                    issue_type="delayed_shipment",
                    severity="high",
                    dataset="shipments",
                    row=row,
                    column_map=shipment_map,
                    entity_id=shipment_id,
                    message=f"Shipment {shipment_id} to {destination} is delayed.",
                    recommended_action=(
                        f"Check dispatch status and notify customer for shipment {shipment_id}."
                    ),
                )
            )

        pending = shipments[_status_mask(shipments, shipment_status_col, "pending")]
        for _, row in pending.iterrows():
            shipment_id = _field_value(row, shipment_map, "shipment_id")
            issues.append(
                _issue_record(
                    issue_type="pending_shipment",
                    severity="medium",
                    dataset="shipments",
                    row=row,
                    column_map=shipment_map,
                    entity_id=shipment_id,
                    message=f"Shipment {shipment_id} is still pending.",
                    recommended_action=f"Confirm loading and planned departure for {shipment_id}.",
                )
            )

    receipts = tables.get("receipts", pd.DataFrame())
    receipt_map = build_column_map(receipts) if not receipts.empty else {}
    if not receipts.empty:
        actual_date = _date_series(receipts, receipt_map.get("actual_date"))
        expected_date = _date_series(receipts, receipt_map.get("expected_date"))
        late_receipts = receipts[actual_date > expected_date]
        for _, row in late_receipts.iterrows():
            receipt_id = _field_value(row, receipt_map, "receipt_id")
            supplier = _field_value(row, receipt_map, "supplier")
            issues.append(
                _issue_record(
                    issue_type="late_receipt",
                    severity="medium",
                    dataset="receipts",
                    row=row,
                    column_map=receipt_map,
                    entity_id=receipt_id,
                    message=f"Receipt {receipt_id} from {supplier} arrived late.",
                    recommended_action=(
                        f"Follow up with {supplier} and check downstream impact for {receipt_id}."
                    ),
                )
            )

    incidents = tables.get("incidents", pd.DataFrame())
    incident_map = build_column_map(incidents) if not incidents.empty else {}
    if not incidents.empty:
        status_col = incident_map.get("status")
        priority_col = incident_map.get("priority")
        high_open = incidents[
            _status_mask(incidents, status_col, "open")
            & _status_mask(incidents, priority_col, "high")
        ]
        for _, row in high_open.iterrows():
            incident_id = _field_value(row, incident_map, "incident_id")
            issues.append(
                _issue_record(
                    issue_type="high_open_incident",
                    severity="critical",
                    dataset="incidents",
                    row=row,
                    column_map=incident_map,
                    entity_id=incident_id,
                    message=f"High-priority incident {incident_id} is open.",
                    recommended_action=f"Assign owner and resolve incident {incident_id} today.",
                )
            )

    return sorted(issues, key=_issue_sort_key)


def _field_value(row: pd.Series, column_map: dict[str, str], field: str) -> Any:
    column = column_map.get(field)
    if column is None or column not in row:
        return ""
    value = row[column]
    if pd.isna(value):
        return ""
    return value


def _issue_record(
    issue_type: str,
    severity: str,
    dataset: str,
    row: pd.Series,
    column_map: dict[str, str],
    entity_id: Any,
    message: str,
    recommended_action: str,
) -> dict[str, Any]:
    return {
        "severity": severity,
        "issue_type": issue_type,
        "dataset": dataset,
        "source_file": row.get("_source_file", ""),
        "source_row": int(row.get("_source_row", 0) or 0),
        "entity_id": entity_id,
        "article_id": _field_value(row, column_map, "article_id"),
        "shipment_id": _field_value(row, column_map, "shipment_id"),
        "receipt_id": _field_value(row, column_map, "receipt_id"),
        "incident_id": _field_value(row, column_map, "incident_id"),
        "description": _field_value(row, column_map, "description"),
        "quantity": _field_value(row, column_map, "quantity"),
        "min_stock": _field_value(row, column_map, "min_stock"),
        "status": _field_value(row, column_map, "status"),
        "location": _field_value(row, column_map, "location"),
        "destination": _field_value(row, column_map, "destination"),
        "supplier": _field_value(row, column_map, "supplier"),
        "message": message,
        "recommended_action": recommended_action,
    }


def _issue_sort_key(issue: dict[str, Any]) -> tuple[int, str, int]:
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    return (
        severity_order.get(str(issue.get("severity")), 9),
        str(issue.get("source_file", "")),
        int(issue.get("source_row") or 0),
    )


def _calculate_metrics(
    shipments: pd.DataFrame,
    shipment_map: dict[str, str],
    receipts: pd.DataFrame,
    receipt_map: dict[str, str],
) -> dict[str, int]:
    shipped_quantity = 0
    received_quantity = 0
    delivered_shipments = 0
    pending_shipments = 0
    on_time_receipts = 0

    if not shipments.empty:
        status_col = shipment_map.get("status")
        quantity_col = shipment_map.get("quantity")
        delivered_mask = _status_mask(shipments, status_col, "delivered")
        if quantity_col:
            shipped_quantity = int(_as_number(shipments.loc[delivered_mask, quantity_col]).sum())
        delivered_shipments = int(delivered_mask.sum())
        pending_shipments = int(_status_mask(shipments, status_col, "pending").sum())

    if not receipts.empty:
        status_col = receipt_map.get("status")
        quantity_col = receipt_map.get("quantity")
        on_time_mask = _status_mask(receipts, status_col, "on_time")
        if quantity_col:
            received_quantity = int(_as_number(receipts.loc[on_time_mask, quantity_col]).sum())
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
