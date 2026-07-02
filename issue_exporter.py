"""Export deterministic issue records for audit and follow-up work."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd


ISSUE_COLUMNS = [
    "severity",
    "issue_type",
    "dataset",
    "source_file",
    "source_row",
    "entity_id",
    "article_id",
    "shipment_id",
    "receipt_id",
    "incident_id",
    "description",
    "quantity",
    "min_stock",
    "status",
    "location",
    "destination",
    "supplier",
    "message",
    "recommended_action",
]


def issue_records_to_dataframe(issue_records: list[dict[str, Any]]) -> pd.DataFrame:
    """Return a stable DataFrame shape for UI display and exports."""
    dataframe = pd.DataFrame(issue_records)
    for column in ISSUE_COLUMNS:
        if column not in dataframe:
            dataframe[column] = ""
    return dataframe[ISSUE_COLUMNS]


def issue_preview_dataframe(
    issue_records: list[dict[str, Any]],
    limit_per_issue: int,
) -> pd.DataFrame:
    """Return the same limited issue examples shown in the briefing/UI."""
    dataframe = issue_records_to_dataframe(issue_records)
    if dataframe.empty:
        return dataframe
    return (
        dataframe.groupby("issue_type", group_keys=False)
        .head(limit_per_issue)
        .reset_index(drop=True)
    )


def export_issue_records(
    issue_records: list[dict[str, Any]],
    output_dir: Path,
    report_date: date | None = None,
) -> Path:
    """Save the full issue list as an XLSX workbook."""
    report_date = report_date or date.today()
    output_dir.mkdir(parents=True, exist_ok=True)
    export_path = output_dir / f"issues_{report_date:%Y-%m-%d}.xlsx"
    export_issue_records_to_excel(issue_records, export_path)
    return export_path


def export_issue_records_to_excel(
    issue_records: list[dict[str, Any]],
    target: Path | BytesIO,
) -> None:
    """Write all issues and per-type sheets to an Excel target."""
    dataframe = issue_records_to_dataframe(issue_records)
    with pd.ExcelWriter(target, engine="openpyxl") as writer:
        dataframe.to_excel(writer, sheet_name="all_issues", index=False)

        if dataframe.empty:
            return

        for issue_type, group in dataframe.groupby("issue_type"):
            sheet_name = str(issue_type)[:31] or "issues"
            group.to_excel(writer, sheet_name=sheet_name, index=False)

        by_file = (
            dataframe.groupby(["source_file", "issue_type"])
            .size()
            .reset_index(name="count")
            .sort_values(["source_file", "issue_type"])
        )
        by_file.to_excel(writer, sheet_name="summary_by_file", index=False)
