"""Create text and Markdown briefing files from processed operational data."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any


def build_local_briefing(summary: dict[str, Any], briefing_date: date | None = None) -> str:
    """Generate a deterministic briefing when Ollama is not configured."""
    briefing_date = briefing_date or date.today()
    metrics = summary.get("metrics", {})
    counts = summary.get("issue_counts", {})

    lines = [
        f"📊 DAILY OPERATIONS BRIEFING - {briefing_date:%d %B %Y}",
        f"Generated: {datetime.now():%H:%M} | Data as of: yesterday EOD",
        "",
        "🔴 CRITICAL (action required today)",
    ]

    critical_lines = []
    for item in summary.get("negative_stock", []):
        critical_lines.append(
            f"• Article {item.get('article_id')}: negative stock "
            f"({item.get('quantity')} units) in {item.get('location')}"
            f"{_source_suffix(item)}"
        )
    negative_articles = {
        negative.get("article_id") for negative in summary.get("negative_stock", [])
    }
    for item in summary.get("critical_stock", []):
        if item.get("article_id") in negative_articles:
            continue
        critical_lines.append(
            f"• Article {item.get('article_id')}: stock at {item.get('quantity')} "
            f"units (minimum: {item.get('min_stock')}) in {item.get('location')}"
            f"{_source_suffix(item)}"
        )
    for item in summary.get("high_open_incidents", []):
        critical_lines.append(
            f"• Incident {item.get('incident_id')}: {item.get('description')} "
            f"({item.get('priority')} priority){_source_suffix(item)}"
        )

    lines.extend(critical_lines or ["• No critical issues detected."])
    lines.extend(
        _overflow_notes(
            [
                ("negative stock records", counts.get("negative_stock", 0), summary.get("negative_stock", [])),
                ("critical stock records", counts.get("critical_stock", 0), summary.get("critical_stock", [])),
                (
                    "high-priority open incidents",
                    counts.get("high_open_incidents", 0),
                    summary.get("high_open_incidents", []),
                ),
            ]
        )
    )
    lines.extend(["", "⚠️ ATTENTION"])

    attention_lines = []
    for item in summary.get("delayed_shipments", []):
        attention_lines.append(
            f"• Shipment {item.get('shipment_id')} to {item.get('destination')}: "
            f"DELAYED{_source_suffix(item)}"
        )
    for item in summary.get("late_receipts", []):
        attention_lines.append(
            f"• Receipt {item.get('receipt_id')} from {item.get('supplier')}: "
            f"arrived late{_source_suffix(item)}"
        )
    for source in summary.get("missing_sources", []):
        attention_lines.append(f"• Missing or empty data source: {source}")

    lines.extend(attention_lines or ["• No delayed shipments or late receipts detected."])
    lines.extend(
        _overflow_notes(
            [
                (
                    "delayed shipments",
                    counts.get("delayed_shipments", 0),
                    summary.get("delayed_shipments", []),
                ),
                ("late receipts", counts.get("late_receipts", 0), summary.get("late_receipts", [])),
            ]
        )
    )
    lines.extend(
        [
            "",
            "✅ COMPLETED YESTERDAY",
            (
                f"• Shipments delivered: {metrics.get('delivered_shipments', 0)} "
                f"of {metrics.get('shipment_rows', 0)}"
            ),
            (
                f"• Receipts on time: {metrics.get('on_time_receipts', 0)} "
                f"of {metrics.get('receipt_rows', 0)}"
            ),
            (
                f"• Units received: {metrics.get('units_received', 0)} | "
                f"Units shipped: {metrics.get('units_shipped', 0)}"
            ),
            "",
            "📦 PENDING",
        ]
    )

    pending = summary.get("pending_shipments", [])
    if pending:
        for item in pending:
            lines.append(
                f"• {item.get('shipment_id')} to {item.get('destination')}: "
                f"departure {item.get('departure_time')} - confirm loading"
                f"{_source_suffix(item)}"
            )
    else:
        lines.append("• No pending shipments in the loaded data.")
    lines.extend(
        _overflow_notes(
            [
                (
                    "pending shipments",
                    counts.get("pending_shipments", 0),
                    summary.get("pending_shipments", []),
                )
            ]
        )
    )

    lines.extend(["", "🎯 RECOMMENDED ACTIONS"])
    lines.extend(_recommended_actions(summary))
    return "\n".join(lines)


def save_briefing(briefing: str, output_dir: Path, briefing_date: date | None = None) -> tuple[Path, Path]:
    """Save the same briefing as plain text and Markdown."""
    briefing_date = briefing_date or date.today()
    output_dir.mkdir(parents=True, exist_ok=True)

    txt_path = output_dir / f"briefing_{briefing_date:%Y-%m-%d}.txt"
    md_path = output_dir / f"briefing_{briefing_date:%Y-%m-%d}.md"

    txt_path.write_text(briefing, encoding="utf-8")
    md_path.write_text(to_markdown(briefing), encoding="utf-8")
    return txt_path, md_path


def _recommended_actions(summary: dict[str, Any]) -> list[str]:
    actions = []

    if summary.get("negative_stock"):
        article = summary["negative_stock"][0].get("article_id")
        actions.append(f"1. Investigate negative stock for article {article}.")

    if summary.get("critical_stock"):
        negative_articles = {
            negative.get("article_id") for negative in summary.get("negative_stock", [])
        }
        low_stock_item = next(
            (
                item for item in summary["critical_stock"]
                if item.get("article_id") not in negative_articles
            ),
            summary["critical_stock"][0],
        )
        article = low_stock_item.get("article_id")
        if article not in negative_articles:
            actions.append(
                f"{len(actions) + 1}. Place urgent replenishment order for article {article}."
            )

    if summary.get("delayed_shipments"):
        shipment = summary["delayed_shipments"][0]
        actions.append(
            f"{len(actions) + 1}. Notify customer about delayed shipment "
            f"{shipment.get('shipment_id')} to {shipment.get('destination')}."
        )

    if not actions:
        actions.append("1. Continue monitoring stock, shipments, and receipts.")

    return actions[:3]


def _source_suffix(item: dict[str, Any]) -> str:
    source_file = item.get("_source_file")
    source_row = item.get("_source_row")
    if source_file and source_row:
        return f" [source: {source_file}, row {source_row}]"
    return ""


def _overflow_notes(sections: list[tuple[str, int, list[dict[str, Any]]]]) -> list[str]:
    notes = []
    for label, total_count, shown_records in sections:
        shown_count = len(shown_records)
        if total_count > shown_count:
            notes.append(f"• Showing {shown_count} of {total_count} {label}.")
    return notes


def to_markdown(briefing: str) -> str:
    """Convert the plain text briefing to Streamlit/GitHub-friendly Markdown."""
    markdown_lines = []
    section_titles = {
        "🔴 CRITICAL",
        "⚠️ ATTENTION",
        "✅ COMPLETED",
        "📦 PENDING",
        "🎯 RECOMMENDED",
    }

    for line in briefing.splitlines():
        if line.startswith("📊 "):
            markdown_lines.append(f"# {line}")
        elif any(line.startswith(title) for title in section_titles):
            markdown_lines.append(f"## {line}")
        elif line.startswith("• "):
            markdown_lines.append(f"- {line[2:]}")
        else:
            markdown_lines.append(line)

    return "\n".join(markdown_lines) + "\n"
