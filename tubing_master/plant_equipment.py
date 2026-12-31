"""Plant equipment catalog — limited shop list, persisted per user/machine."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from tubing_master.app_paths import user_data_root

_PLANT_EQUIPMENT_FILENAME = "plant_equipment.json"
_MANAGED_KEY = "_managed"
_PROCESS_TYPES_KEY = "_process_types"
_LUBRICANTS_KEY = "_lubricants"
_GASES_KEY = "_protective_gases"
_EQUIPMENT_DETAILS_KEY = "_equipment_details"
_GAS_DETAILS_KEY = "_gas_details"
_TABLE_COLUMNS_KEY = "_table_columns"
_DRAWING_METHOD_NAMES_KEY = "_drawing_method_names"
# Canonical drawing methods the plant can rename. Keys stay fixed for the schedule and calculations.
DRAWING_METHOD_KINDS: tuple[str, ...] = (
    "sink_drawing",
    "floating_plug_drawing",
    "long_mandrel_drawing",
    "fixed_plug_drawing",
)
DEFAULT_DRAWING_METHOD_LABELS: Dict[str, str] = {
    "sink_drawing": "Sink Drawing",
    "floating_plug_drawing": "Floating Plug Drawing",
    "long_mandrel_drawing": "Long Mandrel Drawing",
    "fixed_plug_drawing": "Fixed Plug Drawing",
    "short_mandrel_drawing": "Short Mandrel Drawing",
    "tethered_plug_drawing": "Tethered Plug Drawing",
}
DEFAULT_DRAWING_METHOD_PREFIXES: Dict[str, str] = {
    "sink_drawing": "Sink",
    "floating_plug_drawing": "Floating Plug",
    "long_mandrel_drawing": "Long Mandrel",
    "fixed_plug_drawing": "Fixed Plug",
    "short_mandrel_drawing": "Short Mandrel",
    "tethered_plug_drawing": "Tethered Plug",
}
# Free-text details the plant keeps for each equipment / lubricant entry.
DETAIL_FIELDS: tuple[tuple[str, str], ...] = (
    ("model", "Model"),
    ("parameters", "Main Parameters"),
    ("description", "Description"),
)
# Lubricant entries keep supplier information instead.
LUBRICANT_DETAIL_FIELDS: tuple[tuple[str, str], ...] = (
    ("supplier", "Supplier Name"),
    ("product_no", "Product Number"),
    ("description", "Description"),
)
# Protective gas entries keep a description and notes.
GAS_DETAIL_FIELDS: tuple[tuple[str, str], ...] = (
    ("description", "Description"),
    ("notes", "Notes"),
)
# Column layouts of the Equipments & Consumables tables: (key, default label, removable).
# Non-removable columns drive the program (names, μ, die sizes…); they can still be renamed.
TABLE_EQUIPMENT = "equipment"
TABLE_LUBRICANTS = "lubricants"
TABLE_GASES = "gases"
TABLE_DIES = "dies"
DEFAULT_TABLE_COLUMNS: Dict[str, Tuple[Tuple[str, str, bool], ...]] = {
    TABLE_EQUIPMENT: (("name", "Name", False),) + tuple((k, lab, True) for k, lab in DETAIL_FIELDS),
    TABLE_LUBRICANTS: (("name", "Type", False), ("mu", "Friction μ", False))
    + tuple((k, lab, True) for k, lab in LUBRICANT_DETAIL_FIELDS),
    TABLE_GASES: (("name", "Name", False),) + tuple((k, lab, True) for k, lab in GAS_DETAIL_FIELDS),
    TABLE_DIES: (
        ("name", "Name", False),
        ("alpha_deg", "α (°)", False),
        ("id_min_mm", "ID min (mm)", False),
        ("id_max_mm", "ID max (mm)", False),
        ("die_od_mm", "Die OD (mm)", True),
        ("bearing_length_mm", "Bearing Length (mm)", False),
        ("material", "Material", True),
        ("supplier", "Supplier", True),
        ("part_no", "Part no.", True),
        ("in_stock", "In stock", False),
        ("quantity", "Quantity", False),
        ("notes", "Notes", True),
    ),
}
# Keys of columns the user adds (free text).
CUSTOM_COLUMN_PREFIX = "x_"

# Plant-defined process types (e.g. Pickling, Cutting); they never change tube size.
CUSTOM_KIND_PREFIX = "custom_"

# Friction coefficient μ accepted for a stock lubricant (engine PassInput.friction_mu).
LUBRICANT_MU_MIN = 0.001
LUBRICANT_MU_MAX = 0.5

_BUILTIN_LUBRICANTS: tuple[tuple[str, float], ...] = (
    ("Dry / boundary", 0.02),
    ("Low-viscosity oil", 0.04),
    ("Drawing oil — typical", 0.06),
    ("Heavy-duty compound", 0.08),
    ("Soap / stiff compound", 0.10),
    ("High-pressure lubricant", 0.12),
)

_BUILTIN_PROTECTIVE_GASES: tuple[str, ...] = (
    "Air",
    "Nitrogen",
    "Argon",
    "Argon + 6% H₂",
    "Forming gas (H₂/N₂)",
    "Hydrogen",
    "Vacuum / sealed furnace",
)

EQUIPMENT_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("reducer", "Reducer"),
    ("drawing", "Drawing (all drawing methods)"),
    ("annealing", "Annealing"),
    ("straightening", "Straightening"),
    ("sandblasting", "Sandblasting"),
    ("cutting", "Cutting"),
    ("cleaning", "Cleaning"),
)


def plant_equipment_path() -> Path:
    return user_data_root() / _PLANT_EQUIPMENT_FILENAME


def _kind_order() -> tuple[str, ...]:
    from tubing_master.ui.add_process_dialog import PROCESS_KIND_ORDER

    return PROCESS_KIND_ORDER


def _presets() -> Dict[str, List[str]]:
    from tubing_master.ui.add_process_dialog import PROCESS_EQUIPMENT_PRESETS

    return PROCESS_EQUIPMENT_PRESETS


def _empty_catalog() -> Dict[str, List[str]]:
    return {kind: [] for kind in _kind_order()}


def load_plant_equipment() -> Dict[str, List[str]]:
    """Load plant-saved equipment names keyed by process kind."""
    path = plant_equipment_path()
    out = _empty_catalog()
    if not path.is_file():
        return out
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError):
        return out
    if not isinstance(raw, dict):
        return out
    for kind in _kind_order():
        items = raw.get(kind)
        if not isinstance(items, list):
            continue
        seen: set[str] = set()
        cleaned: List[str] = []
        for item in items:
            name = str(item or "").strip()
            key = name.lower()
            if not name or key in seen:
                continue
            seen.add(key)
            cleaned.append(name)
        out[kind] = cleaned
    return out


def _clean_names(items: object) -> List[str]:
    if not isinstance(items, list):
        return []
    seen: set[str] = set()
    out: List[str] = []
    for item in items:
        name = str(item or "").strip()
        key = name.lower()
        if not name or key in seen:
            continue
        seen.add(key)
        out.append(name)
    return out


_RAW_CACHE: Dict[str, object] = {}


def _read_raw() -> dict:
    # Process-type labels are looked up for every schedule row; re-read only when the file changes.
    path = plant_equipment_path()
    try:
        st = path.stat()
    except OSError:
        return {}
    stamp = (str(path), st.st_mtime_ns, st.st_size)
    if _RAW_CACHE.get("stamp") == stamp:
        return dict(_RAW_CACHE.get("raw") or {})
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError):
        return {}
    raw = raw if isinstance(raw, dict) else {}
    _RAW_CACHE["stamp"] = stamp
    _RAW_CACHE["raw"] = raw
    return dict(raw)


def is_custom_process_kind(kind: object) -> bool:
    return str(kind or "").strip().lower().startswith(CUSTOM_KIND_PREFIX)


def _clean_custom_types(items: object) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    seen: set[str] = set()
    if not isinstance(items, list):
        return out
    for item in items:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip().lower()
        label = str(item.get("label") or "").strip()
        if not is_custom_process_kind(key) or not label or key in seen:
            continue
        seen.add(key)
        out.append((key, label))
    return out


def custom_process_types() -> List[Tuple[str, str]]:
    """Plant-defined process types as ``(key, label)``, in the order the plant saved them."""
    return _clean_custom_types(_read_raw().get(_PROCESS_TYPES_KEY))


def custom_process_label(kind: str) -> str:
    key = str(kind or "").strip().lower()
    for k, label in custom_process_types():
        if k == key:
            return label
    # Deleted types still show a readable name on old schedules.
    return key[len(CUSTOM_KIND_PREFIX):].replace("_", " ").title() or "Process"


def _clean_drawing_method_names(raw: object) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not isinstance(raw, dict):
        return out
    seen: set[str] = set()
    for kind in DRAWING_METHOD_KINDS:
        label = str(raw.get(kind) or "").strip()
        default = DEFAULT_DRAWING_METHOD_LABELS[kind]
        if not label or label.lower() == default.lower() or label.lower() in seen:
            continue
        seen.add(label.lower())
        out[kind] = label
    return out


def load_drawing_method_names() -> Dict[str, str]:
    """Plant names for drawing methods, only where they differ from the built-in labels."""
    return _clean_drawing_method_names(_read_raw().get(_DRAWING_METHOD_NAMES_KEY))


def drawing_method_display_label(kind: str) -> str:
    key = str(kind or "").strip().lower()
    return load_drawing_method_names().get(key) or DEFAULT_DRAWING_METHOD_LABELS.get(key, key.replace("_", " ").title())


def drawing_method_step_prefix(kind: str) -> str:
    """Pass Schedule row prefix: the plant name when renamed, otherwise the short built-in prefix."""
    key = str(kind or "").strip().lower()
    custom = load_drawing_method_names().get(key)
    if custom:
        return custom
    return DEFAULT_DRAWING_METHOD_PREFIXES.get(key, drawing_method_display_label(key))


def drawing_kind_for_plant_name(text: object) -> str:
    needle = str(text or "").strip().lower()
    if not needle:
        return ""
    for kind, label in load_drawing_method_names().items():
        if label.lower() == needle:
            return kind
    return ""


def custom_process_key_for_label(label: str, existing: List[str]) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(label or "").strip().lower()).strip("_") or "process"
    key = f"{CUSTOM_KIND_PREFIX}{slug}"
    n = 2
    while key in existing:
        key = f"{CUSTOM_KIND_PREFIX}{slug}_{n}"
        n += 1
    return key


def equipment_categories() -> List[Tuple[str, str]]:
    """Built-in categories followed by plant-defined process types."""
    return list(EQUIPMENT_CATEGORIES) + custom_process_types()


def equipment_category_for_kind(kind: str) -> str:
    """All drawing methods share the drawbench list."""
    key = str(kind or "").strip().lower()
    if key == "drawing" or key.endswith("_drawing"):
        return "drawing"
    return key


def is_equipment_catalog_managed() -> bool:
    return bool(_read_raw().get(_MANAGED_KEY))


def load_managed_equipment() -> Dict[str, List[str]]:
    """Plant equipment per category, as maintained on the Equipments & Consumables tab.

    Before the plant has saved its own list, this is presets plus any equipment added from the
    process dialog, so the first edit starts from what the user already sees.
    """
    raw = _read_raw()
    out: Dict[str, List[str]] = {}
    if raw.get(_MANAGED_KEY):
        for cat, _label in equipment_categories():
            out[cat] = _clean_names(raw.get(cat))
        return out
    catalog = load_plant_equipment()
    for cat, _label in EQUIPMENT_CATEGORIES:
        names = list(_presets().get(cat, [])) + list(catalog.get(cat, []))
        if cat == "drawing":
            for kind in _kind_order():
                if kind.endswith("_drawing"):
                    names.extend(catalog.get(kind, []))
        if cat == "reducer":
            names = [n for n in names if not _is_drawbench_name(n)]
        out[cat] = _clean_names(names)
    return out


def save_managed_equipment(
    catalog: Dict[str, List[str]],
    custom_types: Optional[List[Tuple[str, str]]] = None,
    lubricants: Optional[List[Tuple[str, float]]] = None,
    gases: Optional[List[str]] = None,
    *,
    equipment_details: Optional[Dict[str, Dict[str, Dict[str, str]]]] = None,
    lubricant_details: Optional[Dict[str, Dict[str, str]]] = None,
    gas_details: Optional[Dict[str, Dict[str, str]]] = None,
    drawing_method_names: Optional[Dict[str, str]] = None,
) -> None:
    """Write the plant list; ``None`` keeps what is saved for that part.

    ``equipment_details`` is ``{category: {name (any case): {model, parameters, description}}}``;
    ``lubricant_details`` is ``{lubricant name (any case): {...}}``.
    """
    path = plant_equipment_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    types = custom_process_types() if custom_types is None else _clean_custom_types(
        [{"key": k, "label": lab} for k, lab in custom_types]
    )
    lubs = load_lubricants() if lubricants is None else _clean_lubricants(lubricants)
    gas_names = load_protective_gases() if gases is None else _clean_gases(gases)
    eq_details = load_equipment_details() if equipment_details is None else equipment_details
    lub_details = load_lubricant_details() if lubricant_details is None else lubricant_details
    lub_details = {str(k).lower(): v for k, v in (lub_details or {}).items()}
    g_details = load_gas_details() if gas_details is None else gas_details
    g_details = {str(k).lower(): v for k, v in (g_details or {}).items()}
    gas_fields = detail_fields(TABLE_GASES)
    payload: Dict[str, object] = {
        _MANAGED_KEY: True,
        _PROCESS_TYPES_KEY: [{"key": k, "label": lab} for k, lab in types],
        _LUBRICANTS_KEY: [
            {"name": n, "mu": m, **_clean_lubricant_details(lub_details.get(n.lower()))} for n, m in lubs
        ],
        _GASES_KEY: gas_names,
        _GAS_DETAILS_KEY: {
            n: d for n in gas_names if (d := _clean_details(g_details.get(n.lower()), gas_fields))
        },
    }
    columns = _read_raw().get(_TABLE_COLUMNS_KEY)
    if isinstance(columns, dict):
        payload[_TABLE_COLUMNS_KEY] = columns
    names = load_drawing_method_names() if drawing_method_names is None else _clean_drawing_method_names(drawing_method_names)
    if names:
        payload[_DRAWING_METHOD_NAMES_KEY] = names
    eq_fields = detail_fields(TABLE_EQUIPMENT)
    saved_details: Dict[str, Dict[str, Dict[str, str]]] = {}
    for cat, _label in list(EQUIPMENT_CATEGORIES) + types:
        names = _clean_names(catalog.get(cat) if isinstance(catalog, dict) else None)
        if cat == "reducer":
            names = [n for n in names if not _is_drawbench_name(n)]
        payload[cat] = names
        cat_details = {str(k).lower(): v for k, v in ((eq_details or {}).get(cat) or {}).items()}
        kept = {n: _clean_details(cat_details.get(n.lower()), eq_fields) for n in names}
        kept = {n: d for n, d in kept.items() if d}
        if kept:
            saved_details[cat] = kept
    payload[_EQUIPMENT_DETAILS_KEY] = saved_details
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def reset_managed_equipment() -> None:
    """Forget the plant-maintained list (and plant-defined process types); back to built-in presets.

    Table column layouts are kept.
    """
    path = plant_equipment_path()
    columns = _read_raw().get(_TABLE_COLUMNS_KEY)
    if path.is_file():
        path.unlink()
    _RAW_CACHE.clear()
    if isinstance(columns, dict) and columns:
        path.write_text(json.dumps({_TABLE_COLUMNS_KEY: columns}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def builtin_equipment_presets() -> Dict[str, List[str]]:
    """Preset equipment per built-in category (what Restore Defaults loads into the editor)."""
    return {cat: _clean_names(list(_presets().get(cat, []))) for cat, _label in EQUIPMENT_CATEGORIES}


def save_plant_equipment(catalog: Dict[str, List[str]]) -> None:
    path = plant_equipment_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = _read_raw()
    payload: Dict[str, object] = dict(_empty_catalog())
    for key in (
        _LUBRICANTS_KEY,
        _GASES_KEY,
        _EQUIPMENT_DETAILS_KEY,
        _GAS_DETAILS_KEY,
        _TABLE_COLUMNS_KEY,
        _DRAWING_METHOD_NAMES_KEY,
    ):
        if raw.get(key) is not None:
            payload[key] = raw[key]
    for kind in _kind_order():
        items = catalog.get(kind) if isinstance(catalog, dict) else None
        if not isinstance(items, list):
            continue
        seen: set[str] = set()
        cleaned: List[str] = []
        for item in items:
            name = str(item or "").strip()
            key = name.lower()
            if not name or key in seen:
                continue
            seen.add(key)
            cleaned.append(name)
        payload[kind] = cleaned
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _is_drawbench_name(name: str) -> bool:
    n = str(name or "").strip().lower()
    drawing_presets = {p.lower() for p in _presets().get("drawing", [])}
    return n in drawing_presets or "drawbench" in n or "draw bench" in n


def equipment_choices_for_kind(kind: str) -> List[str]:
    """Built-in presets plus plant-saved names (unique, presets first)."""
    key = str(kind or "").strip().lower()
    if is_custom_process_kind(key):
        return list(load_managed_equipment().get(key, []))
    if is_equipment_catalog_managed():
        managed = load_managed_equipment().get(equipment_category_for_kind(key), [])
        if managed:
            return [n for n in managed if not (key == "reducer" and _is_drawbench_name(n))]
    presets = list(_presets().get(key, []))
    catalog = load_plant_equipment()
    plant = list(catalog.get(key, []))
    if key.endswith("_drawing") and key != "drawing":
        plant.extend(catalog.get("drawing", []))
    seen: set[str] = set()
    out: List[str] = []
    for name in presets + plant:
        n = str(name or "").strip()
        k = n.lower()
        if not n or k in seen:
            continue
        if key == "reducer" and _is_drawbench_name(n):
            continue
        seen.add(k)
        out.append(n)
    return out


def equipment_known_for_kind(kind: str, name: str) -> bool:
    needle = str(name or "").strip().lower()
    if not needle:
        return True
    return any(c.lower() == needle for c in equipment_choices_for_kind(kind))


def add_plant_equipment(kind: str, name: str) -> bool:
    """Append equipment to the plant list for ``kind``. Returns True if newly added."""
    key = str(kind or "").strip().lower()
    if key not in _kind_order() and key not in dict(custom_process_types()):
        return False
    label = str(name or "").strip()
    if not label:
        return False
    if key == "reducer" and _is_drawbench_name(label):
        return False
    if is_equipment_catalog_managed():
        managed = load_managed_equipment()
        cat = equipment_category_for_kind(key)
        names = managed.get(cat, [])
        if any(e.lower() == label.lower() for e in names):
            return False
        managed[cat] = names + [label]
        save_managed_equipment(managed)
        return True
    catalog = load_plant_equipment()
    existing = catalog.get(key, [])
    if any(e.lower() == label.lower() for e in existing):
        return False
    presets = _presets().get(key, [])
    if any(e.lower() == label.lower() for e in presets):
        return False
    existing.append(label)
    catalog[key] = existing
    save_plant_equipment(catalog)
    return True


def _clean_lubricants(items: object) -> List[Tuple[str, float]]:
    """``(name, μ)`` pairs from saved dicts or tuples: unique names, μ within the accepted range."""
    out: List[Tuple[str, float]] = []
    seen: set[str] = set()
    if not isinstance(items, (list, tuple)):
        return out
    for item in items:
        if isinstance(item, dict):
            name, mu = item.get("name"), item.get("mu")
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            name, mu = item
        else:
            continue
        name = str(name or "").strip()
        try:
            mu_f = float(mu)
        except (TypeError, ValueError):
            continue
        if not name or name.lower() in seen or not (LUBRICANT_MU_MIN <= mu_f <= LUBRICANT_MU_MAX):
            continue
        seen.add(name.lower())
        out.append((name, mu_f))
    return out


def builtin_lubricants() -> List[Tuple[str, float]]:
    """Default stock lubricants (what Restore Defaults loads into the editor)."""
    return list(_BUILTIN_LUBRICANTS)


def load_lubricants() -> List[Tuple[str, float]]:
    """Lubricants the plant has in stock as ``(name, μ)``; built-in defaults until the plant saves its own."""
    raw = _read_raw()
    if _LUBRICANTS_KEY in raw:
        return _clean_lubricants(raw.get(_LUBRICANTS_KEY))
    return builtin_lubricants()


def lubricant_label(name: str, mu: float) -> str:
    return f"{str(name or '').strip() or 'Custom'} (μ={float(mu):g})"


def add_plant_lubricant(name: str, mu: float) -> bool:
    """Append a lubricant to the plant stock list. Returns True if newly added."""
    label = str(name or "").strip()
    lubs = load_lubricants()
    if not label or any(n.lower() == label.lower() for n, _m in lubs):
        return False
    new = _clean_lubricants([(label, mu)])
    if not new:
        return False
    save_managed_equipment(load_managed_equipment(), None, lubs + new)
    return True


def _clean_gases(items: object) -> List[str]:
    # "—" is the schedule's "no gas" choice, never a plant entry.
    return [n for n in _clean_names(list(items) if isinstance(items, (list, tuple)) else None) if n != "—"]


def builtin_protective_gases() -> List[str]:
    return list(_BUILTIN_PROTECTIVE_GASES)


def load_protective_gases() -> List[str]:
    """Protective atmospheres the plant uses; built-in defaults until the plant saves its own."""
    raw = _read_raw()
    if _GASES_KEY in raw:
        return _clean_gases(raw.get(_GASES_KEY))
    return builtin_protective_gases()


def add_plant_protective_gas(name: str) -> bool:
    """Append a protective gas to the plant list. Returns True if newly added."""
    label = str(name or "").strip()
    gases = load_protective_gases()
    if not label or label == "—" or any(g.lower() == label.lower() for g in gases):
        return False
    save_managed_equipment(load_managed_equipment(), None, None, gases + [label])
    return True


def _clean_details(d: object, fields: Sequence[Tuple[str, str]] = DETAIL_FIELDS) -> Dict[str, str]:
    if not isinstance(d, dict):
        return {}
    out: Dict[str, str] = {}
    for key, _label in fields:
        v = str(d.get(key) or "").strip()
        if v:
            out[key] = v
    return out


def load_equipment_details() -> Dict[str, Dict[str, Dict[str, str]]]:
    """``{category: {name lower-case: {model, parameters, description}}}`` (only filled-in fields)."""
    raw = _read_raw().get(_EQUIPMENT_DETAILS_KEY)
    fields = detail_fields(TABLE_EQUIPMENT)
    out: Dict[str, Dict[str, Dict[str, str]]] = {}
    if isinstance(raw, dict):
        for cat, entries in raw.items():
            if not isinstance(entries, dict):
                continue
            cat_out = {str(n).strip().lower(): _clean_details(d, fields) for n, d in entries.items()}
            cat_out = {n: d for n, d in cat_out.items() if n and d}
            if cat_out:
                out[str(cat)] = cat_out
    return out


def _clean_lubricant_details(d: object) -> Dict[str, str]:
    """Supplier / product number / description; an earlier Model → product number, Main Parameters → description."""
    if not isinstance(d, dict):
        return {}
    d = dict(d)
    if not d.get("product_no") and d.get("model"):
        d["product_no"] = d["model"]
    if d.get("parameters"):
        d["description"] = "; ".join(x for x in (str(d.get("description") or "").strip(), str(d["parameters"]).strip()) if x)
    return _clean_details(d, detail_fields(TABLE_LUBRICANTS))


def load_lubricant_details() -> Dict[str, Dict[str, str]]:
    """``{lubricant name lower-case: {supplier, product_no, description}}`` (only filled-in fields)."""
    raw = _read_raw().get(_LUBRICANTS_KEY)
    out: Dict[str, Dict[str, str]] = {}
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                d = _clean_lubricant_details(item)
                name = str(item.get("name") or "").strip().lower()
                if name and d:
                    out[name] = d
    return out


def equipment_details_for(kind: str, name: str) -> Dict[str, str]:
    cat = equipment_category_for_kind(kind)
    return load_equipment_details().get(cat, {}).get(str(name or "").strip().lower(), {})


def details_tooltip(details: Dict[str, str], fields: Sequence[Tuple[str, str]] = DETAIL_FIELDS) -> str:
    """One line per filled-in detail, e.g. ``Model: DB-30``."""
    return "\n".join(f"{label}: {details[key]}" for key, label in fields if details.get(key))


def load_gas_details() -> Dict[str, Dict[str, str]]:
    """``{gas name lower-case: {column key: text}}`` for the columns the plant added to Protective Gases."""
    raw = _read_raw().get(_GAS_DETAILS_KEY)
    fields = detail_fields(TABLE_GASES)
    out: Dict[str, Dict[str, str]] = {}
    if isinstance(raw, dict):
        for n, d in raw.items():
            cleaned = _clean_details(d, fields)
            if str(n).strip() and cleaned:
                out[str(n).strip().lower()] = cleaned
    return out


def default_table_columns(table: str) -> List[Tuple[str, str]]:
    return [(k, lab) for k, lab, _rem in DEFAULT_TABLE_COLUMNS[table]]


def is_required_column(table: str, key: str) -> bool:
    """Columns the program relies on: they can be renamed but not removed."""
    return any(k == key and not rem for k, _lab, rem in DEFAULT_TABLE_COLUMNS[table])


def removed_builtin_columns(table: str, columns: Sequence[Tuple[str, str]]) -> List[Tuple[str, str]]:
    shown = {k for k, _lab in columns}
    return [(k, lab) for k, lab, rem in DEFAULT_TABLE_COLUMNS[table] if rem and k not in shown]


def _clean_table_columns(table: str, raw: object) -> List[Tuple[str, str]]:
    defaults = DEFAULT_TABLE_COLUMNS[table]
    if not isinstance(raw, list):
        return default_table_columns(table)
    builtin = {k: lab for k, lab, _rem in defaults}
    out: List[Tuple[str, str]] = []
    seen: set[str] = set()
    for e in raw:
        if not isinstance(e, dict):
            continue
        key = str(e.get("key") or "").strip()
        label = str(e.get("label") or "").strip()
        if not key or key in seen:
            continue
        if key in builtin:
            out.append((key, label or builtin[key]))
        elif key.startswith(CUSTOM_COLUMN_PREFIX) and label:
            out.append((key, label))
        else:
            continue
        seen.add(key)
    for i, (k, lab, rem) in enumerate(defaults):
        if not rem and k not in seen:
            out.insert(min(i, len(out)), (k, lab))
    return out


def load_table_columns(table: str) -> List[Tuple[str, str]]:
    """``(key, label)`` per column of an Equipments & Consumables table, in display order."""
    raw = _read_raw().get(_TABLE_COLUMNS_KEY)
    return _clean_table_columns(table, raw.get(table) if isinstance(raw, dict) else None)


def save_table_columns(table: str, columns: Sequence[Tuple[str, str]]) -> None:
    """Save one table's column layout (everything else in the plant file is kept)."""
    path = plant_equipment_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = _read_raw()
    layouts = dict(raw.get(_TABLE_COLUMNS_KEY) or {})
    layouts[table] = [{"key": k, "label": lab} for k, lab in _clean_table_columns(
        table, [{"key": k, "label": lab} for k, lab in columns]
    )]
    raw[_TABLE_COLUMNS_KEY] = layouts
    path.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def detail_fields(table: str) -> List[Tuple[str, str]]:
    """The free-text columns of a table (all but the name / μ columns), as ``(key, label)``."""
    core = {"name", "mu"} if table != TABLE_DIES else set()
    return [(k, lab) for k, lab in load_table_columns(table) if k not in core]


def new_custom_column_key(label: str, existing: Sequence[str]) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(label or "").strip().lower()).strip("_") or "column"
    key = f"{CUSTOM_COLUMN_PREFIX}{slug}"
    n = 2
    while key in existing:
        key = f"{CUSTOM_COLUMN_PREFIX}{slug}_{n}"
        n += 1
    return key
