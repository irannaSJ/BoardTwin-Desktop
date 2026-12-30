# import csv
# import json
# import os
# from datetime import datetime

# BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# USER_DATA_DIR = os.path.join(BASE_DIR, "user_data")
# BOARDS_DIR = os.path.join(USER_DATA_DIR, "boards")
# REPORTS_DIR = os.path.join(USER_DATA_DIR, "reports")

import csv
import json
import os
import sys
from datetime import datetime

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

USER_DATA_DIR = os.path.join(BASE_DIR, "user_data")
BOARDS_DIR = os.path.join(USER_DATA_DIR, "boards")
REPORTS_DIR = os.path.join(USER_DATA_DIR, "reports")


def ensure_dirs():
    os.makedirs(BOARDS_DIR, exist_ok=True)
    os.makedirs(REPORTS_DIR, exist_ok=True)


def list_boards() -> list:
    """Return a summary list of all JSON board profiles found in user_data/boards/."""
    ensure_dirs()
    boards = []
    for fname in sorted(os.listdir(BOARDS_DIR)):
        if not fname.endswith(".json"):
            continue
        path = os.path.join(BOARDS_DIR, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            boards.append({
                "id": data.get("id", fname[:-5]),
                "name": data.get("name", fname[:-5]),
                "description": data.get("description", ""),
                "file": fname,
            })
        except Exception:
            continue
    return boards


def load_board(board_id: str) -> dict | None:
    """Load a full board profile JSON by its ID."""
    ensure_dirs()
    for fname in os.listdir(BOARDS_DIR):
        if not fname.endswith(".json"):
            continue
        path = os.path.join(BOARDS_DIR, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("id") == board_id or fname[:-5] == board_id:
                return data
        except Exception:
            continue
    return None


def export_csv_report(board_name: str, serial_number: str, operator: str, banks_data: list) -> str:
    """Save a timestamped CSV test report and return its file path."""
    ensure_dirs()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_sn = "".join(c for c in (serial_number or "NO_SN") if c.isalnum() or c in "-_")
    filename = f"Report_{safe_sn}_{ts}.csv"
    filepath = os.path.join(REPORTS_DIR, filename)

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Board", board_name])
        writer.writerow(["Serial Number", serial_number or "N/A"])
        writer.writerow(["Operator", operator or "N/A"])
        writer.writerow(["Timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
        writer.writerow([])
        writer.writerow(["Bank", "Channel", "Pin", "Value", "Unit", "ADC", "Hex", "Status", "Detail", "Op-Amp", "Probe Hint"])

        for bank in banks_data:
            b_title = bank.get("title", bank.get("id", ""))
            for ch in bank.get("channels", []):
                writer.writerow([
                    b_title,
                    ch.get("ch"),
                    ch.get("pin"),
                    ch.get("temp_c"),
                    ch.get("unit", ""),
                    ch.get("adc"),
                    ch.get("hex"),
                    ch.get("status"),
                    ch.get("detail"),
                    ch.get("opamp"),
                    ch.get("probe"),
                ])
    return filepath