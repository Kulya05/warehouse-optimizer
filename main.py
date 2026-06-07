"""Command-line entry point for the daily operations briefing generator."""

from __future__ import annotations

import argparse
import logging
from datetime import date

from pathlib import Path

from config import DATA_DIR, DEFAULT_RECORD_LIMIT, OUTPUT_DIR, build_input_files
from data_processor import build_operational_summary
from file_reader import load_input_files
from llm_client import generate_briefing_with_groq
from report_generator import build_local_briefing, save_briefing


def run(
    data_dir: Path = DATA_DIR,
    use_groq: bool = True,
    record_limit: int = DEFAULT_RECORD_LIMIT,
) -> tuple[str, str]:
    """Load inputs, analyze the data, generate the briefing, and save outputs."""
    tables = load_input_files(build_input_files(data_dir))
    summary = build_operational_summary(tables, record_limit=record_limit)

    briefing = generate_briefing_with_groq(summary) if use_groq else None
    if briefing is None:
        briefing = build_local_briefing(summary, briefing_date=date.today())

    txt_path, md_path = save_briefing(briefing, OUTPUT_DIR, briefing_date=date.today())
    return str(txt_path), str(md_path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a daily operations briefing.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=DATA_DIR,
        help="Folder containing inventory, shipments, receipts, and incidents files.",
    )
    parser.add_argument(
        "--record-limit",
        type=int,
        default=DEFAULT_RECORD_LIMIT,
        help="Maximum detailed records per issue type to include in the LLM summary.",
    )
    parser.add_argument(
        "--no-groq",
        action="store_true",
        help="Skip Groq API and use the deterministic local briefing generator.",
    )
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args()
    txt_path, md_path = run(
        data_dir=args.data_dir,
        use_groq=not args.no_groq,
        record_limit=args.record_limit,
    )
    print("Briefing generated:")
    print(f"- {txt_path}")
    print(f"- {md_path}")


if __name__ == "__main__":
    main()
