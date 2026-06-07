"""Project configuration for the daily operations briefing generator."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "sample_data"
LARGE_DATA_DIR = PROJECT_ROOT / "sample_data_large"
OUTPUT_DIR = PROJECT_ROOT / "output"
DATASET_NAMES = ("inventory", "shipments", "receipts", "incidents")


GROQ_MODEL = "llama-3.3-70b-versatile"
MAX_BRIEFING_WORDS = 300
DEFAULT_RECORD_LIMIT = 10


def build_input_files(data_dir: Path) -> dict[str, Path]:
    """Return expected input paths, preferring CSV when both formats exist."""
    input_files = {}
    for name in DATASET_NAMES:
        csv_path = data_dir / f"{name}.csv"
        xlsx_path = data_dir / f"{name}.xlsx"
        input_files[name] = csv_path if csv_path.exists() else xlsx_path
    return input_files
