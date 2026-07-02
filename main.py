"""Command-line entry point for the daily operations briefing generator."""

from __future__ import annotations

import argparse
import logging
from datetime import date

from pathlib import Path

from config import DATA_DIR, DEFAULT_RECORD_LIMIT, OUTPUT_DIR, OLLAMA_MODEL
from data_processor import build_issue_records, build_operational_summary
from file_reader import load_tables_from_directory
from issue_exporter import export_issue_records
from llm_client import generate_briefing_with_ollama
from report_generator import build_local_briefing, save_briefing


def run(
    data_dir: Path = DATA_DIR,
    use_ollama: bool = True,
    record_limit: int = DEFAULT_RECORD_LIMIT,
    ollama_model: str = OLLAMA_MODEL,
) -> tuple[str, str, str]:
    """Load inputs, analyze the data, generate the briefing, and save outputs."""
    tables, _metadata = load_tables_from_directory(data_dir)
    summary = build_operational_summary(tables, record_limit=record_limit)
    issue_records = build_issue_records(tables)

    briefing = (
        generate_briefing_with_ollama(summary, model=ollama_model)
        if use_ollama
        else None
    )
    if briefing is None:
        briefing = build_local_briefing(summary, briefing_date=date.today())

    txt_path, md_path = save_briefing(briefing, OUTPUT_DIR, briefing_date=date.today())
    issue_path = export_issue_records(issue_records, OUTPUT_DIR, report_date=date.today())
    return str(txt_path), str(md_path), str(issue_path)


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
        "--no-ollama",
        action="store_true",
        help="Skip Ollama and use the deterministic local briefing generator.",
    )
    parser.add_argument(
        "--ollama-model",
        default=OLLAMA_MODEL,
        help="Local Ollama model to use for text generation.",
    )
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args()
    txt_path, md_path, issue_path = run(
        data_dir=args.data_dir,
        use_ollama=not args.no_ollama,
        record_limit=args.record_limit,
        ollama_model=args.ollama_model,
    )
    print("Briefing generated:")
    print(f"- {txt_path}")
    print(f"- {md_path}")
    print(f"- {issue_path}")


if __name__ == "__main__":
    main()
