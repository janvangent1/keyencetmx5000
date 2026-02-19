"""Excel file generation and management for measurement data."""

import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

from openpyxl import Workbook, load_workbook

from .app_paths import get_app_dir

SHEET_NAME = "Measurements"
COLUMNS = ["Timestamp", "Recipe Number", "Tool ID", "Measured Value", "Judgment", "Lot Number"]
JUDGMENT_MAP = {0: "OK", 1: "NG"}


def _to_excel_value(value_str: str) -> float:
    """Convert measured value string to Excel-friendly number. Returns float or 0 for invalid."""
    try:
        return float(value_str)
    except (ValueError, TypeError):
        return 0.0


class ExcelExporter:
    """Manages Excel files for measurement data, one file per lot number."""

    def __init__(self, data_dir: Optional[str] = None):
        if data_dir is None:
            data_dir = get_app_dir() / "data"
        self._data_dir = Path(data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._lot_files: Dict[str, str] = {}  # lot_number -> file path

    def set_data_dir(self, data_dir: str) -> None:
        """Change the output directory. Creates directory if needed."""
        self._data_dir = Path(data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._lot_files.clear()  # New path may have different files

    def get_data_dir(self) -> Path:
        """Return current data directory."""
        return self._data_dir

    def _sanitize_lot_number(self, lot_number: str) -> str:
        """Sanitize lot number for use in filenames."""
        return "".join(c for c in str(lot_number) if c.isalnum() or c in "_-").strip() or "Unknown"

    def get_lot_file_path(self, lot_number: str) -> Optional[str]:
        """Get the file path for a lot number if it exists."""
        key = self._sanitize_lot_number(lot_number)
        return self._lot_files.get(key)

    def create_lot_file(self, lot_number: str) -> str:
        """Create a new Excel file for a lot. Returns the file path."""
        key = self._sanitize_lot_number(lot_number)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"Lot_{key}_{timestamp}.xlsx"
        filepath = self._data_dir / filename
        wb = Workbook()
        ws = wb.active
        ws.title = SHEET_NAME
        for col, header in enumerate(COLUMNS, 1):
            ws.cell(row=1, column=col, value=header)
        # Set Measured Value column (col 4) to number format
        ws.column_dimensions["D"].width = 14
        wb.save(filepath)
        self._lot_files[key] = str(filepath)
        return str(filepath)

    def add_measurement(
        self,
        lot_number: str,
        timestamp: datetime,
        recipe: int,
        tool_data: List[Dict[str, Any]],
    ) -> str:
        """
        Append measurement rows to the lot's Excel file.
        Creates the file if it doesn't exist.
        Returns the file path.
        """
        key = self._sanitize_lot_number(lot_number)
        filepath = self._lot_files.get(key)

        if filepath is None or not os.path.exists(filepath):
            filepath = self.create_lot_file(lot_number)

        wb = load_workbook(filepath)
        ws = wb[SHEET_NAME]
        next_row = ws.max_row + 1

        for td in tool_data:
            judgment_str = JUDGMENT_MAP.get(td.get("judgment", 0), str(td.get("judgment", "")))
            # Convert measured value to number for Excel (avoids text/format errors)
            raw_value = td.get("value", "")
            excel_value = _to_excel_value(raw_value)
            cell_ts = ws.cell(row=next_row, column=1, value=timestamp)
            cell_ts.number_format = "yyyy-mm-dd hh:mm:ss"
            ws.cell(row=next_row, column=2, value=recipe)
            ws.cell(row=next_row, column=3, value=td.get("tool_id", ""))
            cell_val = ws.cell(row=next_row, column=4, value=excel_value)
            cell_val.number_format = "0.000"
            ws.cell(row=next_row, column=5, value=judgment_str)
            ws.cell(row=next_row, column=6, value=lot_number)
            next_row += 1

        wb.save(filepath)
        return filepath

    def ensure_lot_file_exists(self, lot_number: str) -> str:
        """Ensure a lot file exists. Create if not. Returns file path."""
        key = self._sanitize_lot_number(lot_number)
        if key in self._lot_files and os.path.exists(self._lot_files[key]):
            return self._lot_files[key]
        return self.create_lot_file(lot_number)
