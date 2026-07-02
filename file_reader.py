"""Read warehouse CSV and XLSX input files into pandas DataFrames."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import BinaryIO, Iterable

import pandas as pd

from column_detector import canonicalize_columns, detect_file_type
from config import DATASET_NAMES, SUPPORTED_EXTENSIONS


logger = logging.getLogger(__name__)


def read_table(source: Path | BinaryIO, filename: str | None = None) -> pd.DataFrame:
    """Read a CSV or XLSX file and return a normalized DataFrame.

    Missing or broken files return an empty DataFrame. This keeps the briefing
    pipeline running even when one optional data source is unavailable.
    """
    source_name = filename or getattr(source, "name", str(source))
    suffix = Path(source_name).suffix.lower()

    if isinstance(source, Path):
        if not source.exists():
            logger.warning("Input file not found: %s", source)
            return pd.DataFrame()
        read_source = source
    else:
        source.seek(0)
        read_source = source

    try:
        if suffix == ".csv":
            dataframe = pd.read_csv(read_source, sep=None, engine="python")
        elif suffix in {".xlsx", ".xls"}:
            dataframe = pd.read_excel(read_source)
        else:
            logger.warning("Unsupported file type: %s", source_name)
            return pd.DataFrame()
    except Exception as exc:
        logger.error("Could not read %s: %s", source_name, exc)
        return pd.DataFrame()

    dataframe.columns = [
        str(column).strip()
        for column in dataframe.columns
    ]
    dataframe["_source_file"] = Path(source_name).name
    dataframe["_source_row"] = range(2, len(dataframe) + 2)
    logger.info("Loaded %s rows from %s", len(dataframe), Path(source_name).name)
    return dataframe


def load_input_files(filepaths: dict[str, Path]) -> dict[str, pd.DataFrame]:
    """Load all configured input files by logical dataset name."""
    return {name: read_table(path) for name, path in filepaths.items()}


def discover_files(data_dir: Path) -> list[Path]:
    """Return all supported data files in a directory."""
    if not data_dir.exists():
        logger.warning("Data directory not found: %s", data_dir)
        return []
    return [
        path for path in data_dir.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    ]


def load_detected_files(filepaths: Iterable[Path]) -> tuple[dict[str, pd.DataFrame], list[dict[str, object]]]:
    """Load arbitrary files, detect their type, and combine files of the same type."""
    grouped: dict[str, list[pd.DataFrame]] = {name: [] for name in DATASET_NAMES}
    metadata: list[dict[str, object]] = []

    for path in filepaths:
        dataframe = read_table(path)
        detected_type = detect_file_type(path.name, dataframe)
        metadata.append(
            {
                "filename": path.name,
                "detected_type": detected_type,
                "rows": int(len(dataframe)),
                "columns": list(dataframe.columns),
            }
        )
        if detected_type in grouped and not dataframe.empty:
            grouped[detected_type].append(canonicalize_columns(dataframe))

    tables = {
        name: pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        for name, frames in grouped.items()
    }
    return tables, metadata


def load_tables_from_directory(data_dir: Path) -> tuple[dict[str, pd.DataFrame], list[dict[str, object]]]:
    """Load and auto-classify every supported file in a folder."""
    return load_detected_files(discover_files(data_dir))
