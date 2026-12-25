"""Read shop dies from an Excel sheet into die-inventory records (see ``die_inventory.normalize_die_records``)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

# Template / export column order; each field also accepts the aliases below.
DIE_IMPORT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("name", "Name"),
    ("alpha_deg", "Semi-die angle α (°)"),
    ("id_min_mm", "ID min (mm)"),
    ("id_max_mm", "ID max (mm)"),
    ("die_od_mm", "Die OD (mm)"),
    ("bearing_length_mm", "Bearing length (mm)"),
    ("material", "Material"),
    ("supplier", "Supplier"),
    ("part_no", "Part no."),
    ("in_stock", "In stock"),
    ("quantity", "Quantity"),
    ("notes", "Notes"),
)

_ALIASES: dict[str, tuple[str, ...]] = {
    "name": ("name", "die", "die name", "die id", "id", "code", "die code"),
    "alpha_deg": (
        "alpha", "α", "semi die angle", "semi angle", "die angle", "angle", "half angle",
        "semi die angle α", "semi die α", "approach angle",
    ),
    "id_min_mm": (
        "id min", "min id", "id from", "id lower", "minimum id", "bore min", "die id min",
        "die size", "size", "bore", "die bore", "bore diameter",
        "od min", "min od", "od from", "entry od min", "od lower", "minimum od",
    ),
    "id_max_mm": (
        "id max", "max id", "id to", "id upper", "maximum id", "bore max", "die id max",
        "od max", "max od", "od to", "entry od max", "od upper", "maximum od",
    ),
    "die_od_mm": (
        "die od", "outer diameter", "die outer diameter", "casing od", "case od", "insert od", "od",
        "die diameter", "outside diameter",
    ),
    "part_no": ("part no", "part number", "model", "model no", "catalog no", "catalogue no", "product code", "sku"),
    "bearing_length_mm": ("bearing length", "bearing", "land", "land length", "bearing land"),
    "material": ("material", "die material", "grade"),
    "supplier": ("supplier", "vendor", "manufacturer", "maker"),
    "in_stock": ("in stock", "stock", "available", "availability"),
    "quantity": ("quantity", "qty", "count", "pcs", "number"),
    "notes": ("notes", "note", "remarks", "remark", "comment", "comments", "description"),
}

_KNOWN_FIELDS = {f for f, _label in DIE_IMPORT_COLUMNS}
_NUMERIC = {"alpha_deg", "id_min_mm", "id_max_mm", "die_od_mm", "bearing_length_mm", "quantity"}


def _norm_header(text: object) -> str:
    t = str(text or "").strip().lower()
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", t)  # drop units such as "(mm)" / "[°]"
    t = re.sub(r"[^a-z0-9α]+", " ", t)
    return " ".join(t.split())


def _field_for_header(text: object, column_labels: Dict[str, str] | None = None) -> str | None:
    key = _norm_header(text)
    if not key:
        return None
    for label, field in (column_labels or {}).items():
        if _norm_header(label) == key:
            return field
    for field, aliases in _ALIASES.items():
        if key in aliases:
            return field
    return None


def _to_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value or "").strip().lower() in ("y", "yes", "true", "1", "x", "✓", "✔", "in stock", "available")


def read_dies_from_excel(
    path: str | Path, column_labels: Dict[str, str] | None = None
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Dies from the first sheet whose header row names at least two known columns.

    ``column_labels`` maps the plant's own column names (renamed or added columns) to field keys;
    values of added columns (keys not in ``DIE_IMPORT_COLUMNS``) go to ``record["custom"]``.
    Returns ``(records, warnings)``; rows without a name and without any size data are skipped.
    """
    from openpyxl import load_workbook

    wb = load_workbook(str(path), read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            rows = list(ws.iter_rows(values_only=True))
            for h_ix, row in enumerate(rows[:20]):
                cols = {i: f for i, f in enumerate(_field_for_header(c, column_labels) for c in row) if f}
                if len(set(cols.values())) >= 2:
                    return _records_from_rows(rows[h_ix + 1 :], cols, first_row_no=h_ix + 2, sheet=ws.title)
    finally:
        wb.close()
    expected = ", ".join(label for _f, label in DIE_IMPORT_COLUMNS)
    raise ValueError(f"No header row with die columns was found. Expected headers such as: {expected}.")


def _records_from_rows(
    rows: List[tuple], cols: Dict[int, str], *, first_row_no: int, sheet: str
) -> Tuple[List[Dict[str, Any]], List[str]]:
    records: List[Dict[str, Any]] = []
    warnings: List[str] = []
    for offset, row in enumerate(rows):
        row_no = first_row_no + offset
        raw: Dict[str, Any] = {}
        for i, field in cols.items():
            if i < len(row) and field not in raw:
                raw[field] = row[i]
        if all(v is None or str(v).strip() == "" for v in raw.values()):
            continue
        rec: Dict[str, Any] = {}
        bad: List[str] = []
        for field, value in raw.items():
            if value is None or str(value).strip() == "":
                continue
            if field in _NUMERIC:
                try:
                    num = float(str(value).replace(",", "").replace("°", "").replace("mm", "").strip())
                except ValueError:
                    bad.append(field)
                    continue
                rec[field] = int(round(num)) if field == "quantity" else num
            elif field == "in_stock":
                rec[field] = _to_bool(value)
            elif field not in _KNOWN_FIELDS:
                rec.setdefault("custom", {})[field] = str(value).strip()
            else:
                rec[field] = str(value).strip()
        if not rec.get("name") and not any(k in rec for k in ("alpha_deg", "id_min_mm", "id_max_mm")):
            continue
        if bad:
            labels = dict(DIE_IMPORT_COLUMNS)
            warnings.append(
                f"{sheet} row {row_no}: ignored non-numeric " + ", ".join(labels[b] for b in bad) + "."
            )
        lo, hi = rec.get("id_min_mm"), rec.get("id_max_mm")
        if lo is not None and hi is not None and lo > hi:
            rec["id_min_mm"], rec["id_max_mm"] = hi, lo
            warnings.append(f"{sheet} row {row_no}: ID min was larger than ID max; swapped.")
        records.append(rec)
    return records, warnings


_TEMPLATE_EXAMPLE: Dict[str, Any] = {
    "name": "Die D-25",
    "alpha_deg": 12,
    "id_min_mm": 24,
    "id_max_mm": 26,
    "die_od_mm": 40,
    "bearing_length_mm": 3,
    "material": "Tungsten carbide",
    "supplier": "Supplier name",
    "part_no": "WC-2425",
    "in_stock": "Yes",
    "quantity": 2,
    "notes": "Example row — replace or delete",
}


def write_die_import_template(path: str | Path, columns: List[Tuple[str, str]] | None = None) -> None:
    """Template with ``columns`` as ``(field key, header)`` (default: ``DIE_IMPORT_COLUMNS``)."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    cols = list(columns) if columns else list(DIE_IMPORT_COLUMNS)
    wb = Workbook()
    ws = wb.active
    ws.title = "Dies"
    ws.append([label for _f, label in cols])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.append([_TEMPLATE_EXAMPLE.get(f, "") for f, _label in cols])
    for i, (_f, label) in enumerate(cols, start=1):
        ws.column_dimensions[get_column_letter(i)].width = max(10, min(32, len(label) + 6))
    wb.save(str(path))
