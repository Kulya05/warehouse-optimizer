# Daily Operations Briefing Generator

Python command-line tool that turns warehouse and logistics spreadsheets into a concise daily operations briefing. It reads CSV/XLSX inputs, detects operational risks, summarizes the data, and generates both plain-text and Markdown reports.

The project is designed to be easy to explain in a technical interview: each module has one responsibility, API keys stay outside the code, and the pipeline still works in offline demo mode.

## Features

- Reads CSV files with automatic delimiter detection.
- Reads XLSX workbooks through `pandas` and `openpyxl`.
- Detects negative stock, low stock, delayed shipments, late receipts, pending shipments, and high-priority open incidents.
- Computes daily metrics such as delivered shipments, on-time receipts, shipped units, and received units.
- Sends only a compact processed summary to Groq, never full raw spreadsheets.
- Limits detailed issue examples for large files while preserving full issue counts.
- Falls back to a deterministic local report when Groq is not installed or `GROQ_API_KEY` is missing.
- Writes reports to `output/` as `briefing_YYYY-MM-DD.txt` and `briefing_YYYY-MM-DD.md`.

## Architecture

```text
CSV/XLSX input files
        |
        v
file_reader.py          loads files safely into DataFrames
        |
        v
data_processor.py       detects issues and builds compact summary
        |
        v
llm_client.py           optionally generates briefing with Groq
        |
        v
report_generator.py     writes TXT and Markdown output
```

## Project Structure

```text
operations_briefing/
├── main.py
├── config.py
├── file_reader.py
├── data_processor.py
├── llm_client.py
├── report_generator.py
├── sample_data/
├── sample_data_large/
├── output/
├── requirements.txt
├── .env.example
└── .gitignore
```

## Input Files

The tool expects these dataset names in the selected data folder:

| Dataset | Supported file names | Purpose |
| --- | --- | --- |
| Inventory | `inventory.csv` or `inventory.xlsx` | Current stock, minimum stock, warehouse location |
| Shipments | `shipments.csv` or `shipments.xlsx` | Outbound shipments and delivery status |
| Receipts | `receipts.csv` or `receipts.xlsx` | Inbound supplier receipts |
| Incidents | `incidents.csv` or `incidents.xlsx` | Operational issues and priorities |

If both CSV and XLSX exist for the same dataset, CSV is preferred. Missing files are logged and treated as empty inputs, so the pipeline can still produce a briefing.

## Setup

```powershell
cd C:\optimizer\operations_briefing
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a local `.env` file for Groq:

```powershell
Copy-Item .env.example .env
```

Then set your key:

```text
GROQ_API_KEY=your_key_here
```

`.env` is ignored by Git.

## Run

Generate a briefing with Groq when `GROQ_API_KEY` is available:

```powershell
python main.py
```

Run in offline demo mode:

```powershell
python main.py --no-groq
```

Run against the large XLSX sample set:

```powershell
python main.py --no-groq --data-dir sample_data_large --record-limit 5
```

Useful options:

```text
--data-dir       Folder containing input files. Defaults to sample_data.
--record-limit   Maximum detailed examples per issue type. Defaults to 10.
--no-groq        Skip Groq and use the local report generator.
```

## Large File Check

The included `sample_data_large/` dataset contains:

- `inventory.xlsx`: 25,000 rows
- `shipments.xlsx`: 50,000 rows
- `receipts.xlsx`: 35,000 rows
- `incidents.xlsx`: 12,000 rows

On the local test run, loading and processing 122,000 rows took about 17 seconds. Spreadsheet loading is the slow part; issue detection itself took under a second. For larger production files, the next optimization would be streaming XLSX reads or replacing spreadsheet input with CSV/parquet exports.

## Output

Reports are saved in `output/`:

```text
output/
├── briefing_YYYY-MM-DD.txt
└── briefing_YYYY-MM-DD.md
```

The generated briefing prioritizes critical issues, then attention items, completed work, pending work, and recommended actions.

## Security Notes

- Do not commit `.env`.
- Store API keys only in environment variables or `.env`.
- The Groq request receives only compact summary data, not entire spreadsheets.
- `output/`, `.venv/`, and Python caches are ignored by Git.

## Interview Talking Points

- The code separates I/O, processing, LLM integration, and report generation.
- The processor catches business problems before the LLM, which makes the output more reliable and cheaper to generate.
- The fallback report makes the project demonstrable without external services.
- Large file handling is controlled by summary limits: counts remain accurate, but prompts stay small.
