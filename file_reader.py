"""Read warehouse CSV and XLSX input files into pandas DataFrames."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd


logger = logging.getLogger(__name__)


def read_table(filepath: Path) -> pd.DataFrame:
    """Read a CSV or XLSX file and return a normalized DataFrame.

    Missing or broken files return an empty DataFrame. This keeps the briefing
    pipeline running even when one optional data source is unavailable.
    """
    filepath = Path(filepath)

    if not filepath.exists():
        logger.warning("Input file not found: %s", filepath)
        return pd.DataFrame()

    try:
        if filepath.suffix.lower() == ".csv":
            dataframe = pd.read_csv(filepath, sep=None, engine="python")
        elif filepath.suffix.lower() in {".xlsx", ".xls"}:
            dataframe = pd.read_excel(filepath)
        else:
            logger.warning("Unsupported file type: %s", filepath)
            return pd.DataFrame()
    except Exception as exc:
        logger.error("Could not read %s: %s", filepath, exc)
        return pd.DataFrame()

    dataframe.columns = [
        str(column).strip().lower().replace(" ", "_")
        for column in dataframe.columns
    ]
    logger.info("Loaded %s rows from %s", len(dataframe), filepath.name)
    return dataframe


def load_input_files(filepaths: dict[str, Path]) -> dict[str, pd.DataFrame]:
    """Load all configured input files by logical dataset name."""
    return {name: read_table(path) for name, path in filepaths.items()}
