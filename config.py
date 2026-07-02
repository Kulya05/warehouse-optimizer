"""Project configuration for the daily operations briefing generator."""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

if load_dotenv is not None:
    load_dotenv()


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "sample_data"
UNIVERSAL_DATA_DIR = PROJECT_ROOT / "sample_data_universal"
LARGE_DATA_DIR = PROJECT_ROOT / "sample_data_large"
OUTPUT_DIR = PROJECT_ROOT / "output"
DATASET_NAMES = ("inventory", "shipments", "receipts", "incidents")


OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
MAX_BRIEFING_WORDS = 300
DEFAULT_RECORD_LIMIT = 10

SUPPORTED_EXTENSIONS = (".csv", ".xlsx", ".xls")

COLUMN_ALIASES = {
    "article_id": [
        "article_id", "article", "sku", "product_id", "item_id", "id", "code",
        "kod", "код", "артикул", "artykuł", "artykul",
    ],
    "description": [
        "description", "name", "product_name", "item_name", "product", "товар",
        "назва", "nazwa", "opis",
    ],
    "quantity": [
        "quantity", "qty", "amount", "stock", "units", "on_hand", "available",
        "кількість", "залишок", "ilosc", "ilość", "stan", "qty_available",
    ],
    "min_stock": [
        "min_stock", "minimum", "min", "min_qty", "reorder_point", "safety_stock",
        "мінімум", "minimalny", "minimum_stock",
    ],
    "location": [
        "location", "zone", "warehouse", "bin", "slot", "склад", "локація",
        "lokalizacja", "magazyn",
    ],
    "status": ["status", "state", "статус", "стан", "status_zamowienia"],
    "shipment_id": ["shipment_id", "shipment", "dispatch_id", "order_id", "delivery_id"],
    "destination": ["destination", "city", "customer_city", "dest", "kierunek", "miasto"],
    "departure_time": ["departure_time", "dispatch_time", "planned_time", "time", "godzina"],
    "receipt_id": ["receipt_id", "receipt", "receiving_id", "arrival_id"],
    "supplier": ["supplier", "vendor", "dostawca", "постачальник"],
    "expected_date": ["expected_date", "planned_date", "eta", "due_date", "planowana_data"],
    "actual_date": ["actual_date", "arrival_date", "received_date", "rzeczywista_data"],
    "incident_id": ["incident_id", "incident", "issue_id", "problem_id"],
    "priority": ["priority", "severity", "пріоритет", "priorytet", "ważność", "waznosc"],
    "type": ["type", "category", "kind", "тип", "kategoria"],
}

FILE_TYPE_KEYWORDS = {
    "inventory": [
        "inventory", "stock", "warehouse", "items", "products", "залишки",
        "інвентар", "склад", "magazyn", "stany", "zapasy",
    ],
    "shipments": [
        "shipment", "shipments", "dispatch", "delivery", "deliveries", "orders",
        "відправлення", "wysylki", "wysyłki", "dostawy",
    ],
    "receipts": [
        "receipt", "receipts", "incoming", "arrival", "receiving", "goods_in",
        "надходження", "przyjecia", "przyjęcia", "dostawy_we",
    ],
    "incidents": [
        "incident", "incidents", "issue", "issues", "problem", "error", "quality",
        "проблема", "incydenty", "problemy",
    ],
}


def build_input_files(data_dir: Path) -> dict[str, Path]:
    """Return expected input paths, preferring CSV when both formats exist."""
    input_files = {}
    for name in DATASET_NAMES:
        csv_path = data_dir / f"{name}.csv"
        xlsx_path = data_dir / f"{name}.xlsx"
        input_files[name] = csv_path if csv_path.exists() else xlsx_path
    return input_files
