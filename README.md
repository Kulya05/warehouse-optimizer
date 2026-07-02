# Warehouse Optimizer v2

Local-first Python tool for generating daily warehouse and logistics briefings from messy CSV/XLSX files.

The project reads multiple spreadsheets, auto-detects file types and column names, finds operational issues with deterministic business rules, and generates a manager-ready report. It can use a local Ollama model for wording, but it always has an offline fallback report that does not require AI.

## Why Local-First

In corporate logistics environments, operational files can contain confidential stock, shipment, customer, supplier, and incident data. This version is designed so data does not need to leave the local machine:

- Ollama runs locally at `http://localhost:11434`.
- The app sends only a compact processed summary to the local model.
- If Ollama is unavailable, the report is still generated deterministically without any LLM.
- No external API key is required for the default flow.

Ollama itself is free to install and many local models are free to run, subject to their licenses. The practical cost is hardware, RAM/VRAM, disk space, and electricity. Paid alternatives are only needed if you choose a hosted GPU/API provider or a paid enterprise model. The safest no-cost fallback is the built-in deterministic report generator.

## Features

- Multi-file CSV/XLSX reading.
- Automatic CSV delimiter detection.
- Automatic file type detection: inventory, shipments, receipts, incidents.
- Flexible column detection with aliases such as `quantity`, `Qty`, `Ilość`, `stock`, `SKU`, `Artykuł`, `status`, `stan`.
- Graceful handling when optional files or columns are missing.
- Rule-based issue detection before any AI generation.
- Local Ollama generation with offline fallback.
- Streamlit UI with upload, file type override, metrics, report preview, and download.
- Full deterministic issue export with source file, source row, severity, and recommended action.
- CLI mode for repeatable demos and batch runs.

## Architecture

```text
CSV/XLSX files
    |
    v
file_reader.py          reads files and groups detected file types
    |
    v
column_detector.py      maps messy column names to canonical fields
    |
    v
data_processor.py       applies business rules and creates compact summary
    |
    v
llm_client.py           optionally asks local Ollama to write the briefing
    |
    v
report_generator.py     deterministic TXT/Markdown report output
issue_exporter.py       full XLSX issue export with source rows
```

## Project Structure

```text
operations_briefing/
├── app.py
├── main.py
├── config.py
├── column_detector.py
├── file_reader.py
├── data_processor.py
├── llm_client.py
├── report_generator.py
├── issue_exporter.py
├── sample_data/
├── sample_data_universal/
├── sample_data_large/
├── output/
├── requirements.txt
└── README.md
```

## Setup

```powershell
cd C:\optimizer\operations_briefing
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Optional `.env`:

```powershell
Copy-Item .env.example .env
```

```text
OLLAMA_MODEL=llama3.2
OLLAMA_URL=http://localhost:11434/api/generate
```

## Ollama Setup

Install Ollama from `https://ollama.com`, then pull a local model:

```powershell
ollama pull llama3.2
```

Alternative:

```powershell
ollama pull mistral
```

## Run CLI

Offline deterministic report:

```powershell
python main.py --no-ollama --data-dir sample_data_universal
```

Local AI report with Ollama:

```powershell
python main.py --data-dir sample_data_universal
```

Large XLSX demo:

```powershell
python main.py --no-ollama --data-dir sample_data_large --record-limit 5
```

Useful options:

```text
--data-dir        Folder containing CSV/XLSX files.
--record-limit    Maximum detailed examples per issue type.
--no-ollama       Skip local AI and use deterministic fallback.
--ollama-model    Local Ollama model name. Defaults to llama3.2.
```

## Run Streamlit UI

```powershell
streamlit run app.py
```

The UI allows uploading several files at once, reviewing detected file types, correcting them manually, generating a report, and downloading the final Markdown file.

## Business Rules

The deterministic processor detects:

- Negative stock: `quantity < 0`
- Low stock: `quantity < min_stock`
- Delayed shipments: status similar to `delayed`
- Pending shipments: status similar to `pending`
- Late receipts: `actual_date > expected_date`
- Critical incidents: open status and high priority

Every detected issue can be exported with:

- source file;
- source row;
- issue type;
- severity;
- entity ID;
- human-readable message;
- recommended action.

It also calculates:

- delivered shipments
- pending shipments
- on-time receipts
- units shipped
- units received

## Demo Data

`sample_data_universal/` contains files with mixed schemas:

- standard English columns
- Polish columns such as `Artykuł`, `Ilość`, `Minimum`, `Lokalizacja`
- abbreviated columns such as `SKU`, `Qty`
- mixed CSV and XLSX formats

This is the main demo folder for proving that the tool is no longer tied to one exact spreadsheet format.

## Presentation Summary

The key design choice is separating deterministic analysis from AI wording:

```text
Spreadsheets -> business rules -> compact summary -> local Ollama wording -> report
```

The AI does not discover facts from raw spreadsheets. Python finds the operational issues first. The local model only turns those findings into a concise manager briefing.
