"""Detect file types and map flexible column names to canonical fields."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from config import COLUMN_ALIASES, FILE_TYPE_KEYWORDS


def normalize_label(value: object) -> str:
    """Normalize labels so `Qty`, `qty`, and `qty ` compare the same way."""
    text = str(value).strip().lower()
    text = re.sub(r"[\s\-_./]+", "", text)
    return text


def find_column(dataframe: pd.DataFrame, field_name: str) -> str | None:
    """Find the best matching column for a canonical field name."""
    aliases = COLUMN_ALIASES.get(field_name, [field_name])
    normalized_aliases = {normalize_label(alias) for alias in aliases}

    for column in dataframe.columns:
        if normalize_label(column) in normalized_aliases:
            return column
    return None


def build_column_map(dataframe: pd.DataFrame) -> dict[str, str]:
    """Return all canonical fields found in a DataFrame."""
    return {
        field_name: column
        for field_name in COLUMN_ALIASES
        if (column := find_column(dataframe, field_name)) is not None
    }


def canonicalize_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Rename recognized columns to canonical names before combining files."""
    column_map = build_column_map(dataframe)
    rename_map = {
        source_column: canonical_name
        for canonical_name, source_column in column_map.items()
        if source_column != canonical_name
    }
    return dataframe.rename(columns=rename_map)


def detect_file_type(filename: str | Path, dataframe: pd.DataFrame) -> str:
    """Detect a dataset type from filename first, then from discovered columns."""
    normalized_name = normalize_label(Path(filename).name)
    for file_type, keywords in FILE_TYPE_KEYWORDS.items():
        if any(normalize_label(keyword) in normalized_name for keyword in keywords):
            return file_type

    columns = set(build_column_map(dataframe))
    if {"quantity", "min_stock"} <= columns:
        return "inventory"
    if {"shipment_id", "destination"} & columns and "status" in columns:
        return "shipments"
    if {"expected_date", "actual_date"} <= columns:
        return "receipts"
    if {"incident_id", "priority"} <= columns:
        return "incidents"
    return "unknown"
