"""Streamlit UI for the daily operations briefing generator."""

from __future__ import annotations

from datetime import date
from io import BytesIO

import pandas as pd
import streamlit as st

from column_detector import canonicalize_columns, detect_file_type
from config import DATASET_NAMES, DEFAULT_RECORD_LIMIT, OLLAMA_MODEL
from data_processor import build_issue_records, build_operational_summary
from file_reader import read_table
from issue_exporter import (
    export_issue_records_to_excel,
    issue_preview_dataframe,
    issue_records_to_dataframe,
)
from llm_client import check_ollama_status, generate_briefing_with_ollama
from report_generator import build_local_briefing, to_markdown


FILE_TYPE_OPTIONS = [*DATASET_NAMES, "unknown"]


def _combine_tables(grouped_frames: dict[str, list[pd.DataFrame]]) -> dict[str, pd.DataFrame]:
    return {
        file_type: pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        for file_type, frames in grouped_frames.items()
    }


def main() -> None:
    st.set_page_config(page_title="Operations Briefing Generator", layout="wide")
    st.title("📊 Operations Briefing Generator")

    uploaded_files = st.file_uploader(
        "Upload CSV or XLSX files",
        accept_multiple_files=True,
        type=["csv", "xlsx", "xls"],
    )

    record_limit = st.sidebar.number_input(
        "Detailed records per issue",
        min_value=1,
        max_value=50,
        value=DEFAULT_RECORD_LIMIT,
    )
    ollama_model = st.sidebar.text_input("Ollama model", value=OLLAMA_MODEL)
    use_ollama = st.sidebar.toggle("Use local Ollama", value=True)

    ollama_available = check_ollama_status(ollama_model) if use_ollama else False
    if use_ollama and ollama_available:
        st.sidebar.success("Local AI is active")
    elif use_ollama:
        st.sidebar.warning("Local AI unavailable; fallback report will be used")
    else:
        st.sidebar.info("AI disabled; fallback report will be used")

    grouped_frames: dict[str, list[pd.DataFrame]] = {name: [] for name in DATASET_NAMES}
    total_rows = 0

    if uploaded_files:
        st.subheader("Detected files")
        for uploaded_file in uploaded_files:
            dataframe = read_table(uploaded_file, filename=uploaded_file.name)
            detected_type = detect_file_type(uploaded_file.name, dataframe)
            total_rows += len(dataframe)

            default_index = FILE_TYPE_OPTIONS.index(detected_type)
            selected_type = st.selectbox(
                f"{uploaded_file.name} ({len(dataframe)} rows)",
                FILE_TYPE_OPTIONS,
                index=default_index,
                key=f"type-{uploaded_file.name}",
            )

            if selected_type in DATASET_NAMES and not dataframe.empty:
                grouped_frames[selected_type].append(canonicalize_columns(dataframe))

        tables = _combine_tables(grouped_frames)
        summary = build_operational_summary(tables, record_limit=int(record_limit))
        issue_records = build_issue_records(tables)
        issue_preview = issue_preview_dataframe(issue_records, int(record_limit))
        counts = summary["issue_counts"]

        critical_count = (
            counts.get("negative_stock", 0)
            + counts.get("critical_stock", 0)
            + counts.get("high_open_incidents", 0)
        )

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Files", len(uploaded_files))
        col2.metric("Critical issues", critical_count)
        col3.metric("Delayed shipments", counts.get("delayed_shipments", 0))
        col4.metric("Rows processed", total_rows)

        st.subheader("Detailed issue preview")
        if issue_preview.empty:
            st.info("No issues detected in the uploaded files.")
        else:
            st.dataframe(
                issue_preview[
                    [
                        "severity",
                        "issue_type",
                        "source_file",
                        "source_row",
                        "entity_id",
                        "message",
                        "recommended_action",
                    ]
                ],
                use_container_width=True,
                hide_index=True,
            )

            all_issues_df = issue_records_to_dataframe(issue_records)
            st.caption(
                f"Showing up to {int(record_limit)} records per issue type. "
                f"Full issue list contains {len(all_issues_df)} rows."
            )

            issue_export = BytesIO()
            export_issue_records_to_excel(issue_records, issue_export)
            st.download_button(
                "Download full issue list (XLSX)",
                data=issue_export.getvalue(),
                file_name=f"issues_{date.today():%Y-%m-%d}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

        if st.button("Generate briefing", type="primary"):
            with st.spinner("Processing data..."):
                briefing = None
                if use_ollama:
                    briefing = generate_briefing_with_ollama(summary, model=ollama_model)
                if briefing is None:
                    briefing = build_local_briefing(summary)

            briefing_markdown = to_markdown(briefing)
            st.markdown(briefing_markdown)
            st.download_button(
                "Download Markdown",
                data=briefing_markdown,
                file_name=f"briefing_{date.today():%Y-%m-%d}.md",
                mime="text/markdown",
            )


if __name__ == "__main__":
    main()
