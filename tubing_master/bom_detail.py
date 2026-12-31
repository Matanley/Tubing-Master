"""Pass-by-pass BOM rows (dies, mandrel/plug, auxiliary processes) from project + schedule."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from tubing_master.engine import annulus_od_id_trajectory, drawing_pass_dicts
from tubing_master.plant_equipment import (
    DRAWING_METHOD_KINDS,
    custom_process_label,
    drawing_kind_for_plant_name,
    drawing_method_display_label,
    drawing_method_step_prefix,
    is_custom_process_kind,
)

_PROCESS_KIND_LABELS: Dict[str, str] = {
    "reducer": "Reducer",
    "drawing": "Drawing",
    "sink_drawing": "Sink Drawing",
    "floating_plug_drawing": "Floating Plug Drawing",
    "long_mandrel_drawing": "Long Mandrel Drawing",
    "fixed_plug_drawing": "Fixed Plug Drawing",
    "short_mandrel_drawing": "Short Mandrel Drawing",
    "tethered_plug_drawing": "Tethered Plug Drawing",
    "annealing": "Annealing",
    "straightening": "Straightening",
    "sandblasting": "Sandblasting",
    "cutting": "Cutting",
    "cleaning": "Cleaning",
}

_PROCESS_STEP_PREFIXES: Dict[str, str] = {
    "reducer": "Reducer",
    "drawing": "Drawing",
    "sink_drawing": "Sink",
    "floating_plug_drawing": "Floating Plug",
    "long_mandrel_drawing": "Long Mandrel",
    "fixed_plug_drawing": "Fixed Plug",
    "short_mandrel_drawing": "Short Mandrel",
    "tethered_plug_drawing": "Tethered Plug",
    "annealing": "Annealing",
    "straightening": "Straightening",
    "sandblasting": "Sandblasting",
    "cutting": "Cutting",
    "cleaning": "Cleaning",
}

_AUX_KINDS = frozenset({"reducer", "annealing", "straightening", "sandblasting", "cutting", "cleaning"})
_DRAW_KINDS = frozenset(
    {
        "drawing",
        "sink_drawing",
        "floating_plug_drawing",
        "long_mandrel_drawing",
        "fixed_plug_drawing",
        "short_mandrel_drawing",
        "tethered_plug_drawing",
    }
)


def _drawing_kind_from_method(method: str) -> str:
    named = drawing_kind_for_plant_name(method)
    if named:
        return named
    m = (method or "").strip().lower()
    if "floating" in m and "plug" in m:
        return "floating_plug_drawing"
    if "tethered" in m and "plug" in m:
        return "tethered_plug_drawing"
    if "fixed" in m and "plug" in m:
        return "fixed_plug_drawing"
    if "short" in m and "mandrel" in m:
        return "short_mandrel_drawing"
    if "long" in m and "mandrel" in m:
        return "long_mandrel_drawing"
    if "mandrel" in m:
        return "long_mandrel_drawing"
    if "plug" in m:
        return "floating_plug_drawing"
    if "sink" in m or "rodless" in m:
        return "sink_drawing"
    return "drawing"


def _normalize_kind(raw: Any, *, area_reduction: float = 0.0) -> str:
    s = str(raw or "").strip().lower()
    if "(" in s:
        s = s.split("(", 1)[0].strip()
    s = s.replace("-", "_").replace(" ", "_")
    aliases = {
        "draw": "drawing",
        "drawing_pass": "drawing",
        "sink": "sink_drawing",
        "rodless": "sink_drawing",
        "rodless_drawing": "sink_drawing",
        "floating_plug": "floating_plug_drawing",
        "long_mandrel": "long_mandrel_drawing",
        "fixed_plug": "fixed_plug_drawing",
        "short_mandrel": "short_mandrel_drawing",
        "tethered_plug": "tethered_plug_drawing",
        "ht": "annealing",
        "heat_treatment": "annealing",
        "anneal": "annealing",
        "straightend": "straightening",
        "straightending": "straightening",
        "straighten": "straightening",
        "blast": "sandblasting",
        "sand_blast": "sandblasting",
        "sandblast": "sandblasting",
        "cut": "cutting",
        "cut_off": "cutting",
        "cutoff": "cutting",
        "sawing": "cutting",
        "clean": "cleaning",
        "washing": "cleaning",
        "degreasing": "cleaning",
        "reduce": "reducer",
        "incoming": "reducer",
        "incoming_tube": "reducer",
    }
    s = aliases.get(s, s)
    if s in _PROCESS_KIND_LABELS or is_custom_process_kind(s):
        return s
    named = drawing_kind_for_plant_name(raw) or drawing_kind_for_plant_name(s.replace("_", " "))
    if named:
        return named
    if float(area_reduction or 0.0) > 0.0:
        return "drawing"
    return "drawing"


def _kind_label(kind: str, *, fallback_method: str = "") -> str:
    k = _normalize_kind(kind)
    if is_custom_process_kind(k):
        return custom_process_label(k)
    if k == "drawing" and fallback_method:
        mapped = _drawing_kind_from_method(fallback_method)
        if mapped != "drawing":
            k = mapped
    if k in DRAWING_METHOD_KINDS:
        return drawing_method_display_label(k)
    return _PROCESS_KIND_LABELS.get(k, k.replace("_", " ").title())


def _step_prefix(kind: str, *, fallback_method: str = "") -> str:
    k = _normalize_kind(kind)
    if k == "drawing" and fallback_method:
        mapped = _drawing_kind_from_method(fallback_method)
        if mapped != "drawing":
            k = mapped
    if k in DRAWING_METHOD_KINDS:
        return drawing_method_step_prefix(k)
    return _PROCESS_STEP_PREFIXES.get(k, _kind_label(k))


def _is_aux(kind: str) -> bool:
    k = _normalize_kind(kind)
    return k in _AUX_KINDS or is_custom_process_kind(k)


def _is_draw_kind(kind: str) -> bool:
    return _normalize_kind(kind) in _DRAW_KINDS


def merge_bom_detail_notes(
    saved_rows: List[Dict[str, Any]], fresh_rows: List[Dict[str, Any]]
) -> None:
    """
    Copy Notes from a previous detail_rows list onto freshly computed rows when
    (pass index, row_kind, kind) matches — survives pass-count changes better than
    row-index merge. Mutates fresh_rows in place.
    """

    def _key(r: Dict[str, Any]) -> tuple:
        return (int(r.get("pass", 0)), str(r.get("row_kind", "")), str(r.get("kind", "")))

    notes_map = {_key(r): str(r.get("notes", "")) for r in saved_rows}
    for row in fresh_rows:
        k = _key(row)
        if k in notes_map:
            row["notes"] = notes_map[k]


def _is_sink_kind(kind: str, *, fallback_method: str = "") -> bool:
    k = _normalize_kind(kind)
    if k == "sink_drawing":
        return True
    if k in (
        "reducer",
        "floating_plug_drawing",
        "long_mandrel_drawing",
        "fixed_plug_drawing",
        "short_mandrel_drawing",
        "tethered_plug_drawing",
    ):
        return False
    m = (fallback_method or "").lower()
    return "sink" in m or "rodless" in m


def _process_notes(p: Dict[str, Any], *, kind: str) -> str:
    parts: List[str] = []
    temp = str(p.get("temperature", "") or "").strip()
    time_s = str(p.get("time", "") or "").strip()
    gas = str(p.get("protective_gas", "") or "").strip()
    if kind == "annealing" or gas:
        if temp or time_s or gas:
            ht = []
            if temp:
                ht.append(f"T={temp} °C")
            if time_s:
                ht.append(f"{time_s} min")
            if gas:
                ht.append(gas)
            parts.append(", ".join(ht))
    note = str(p.get("notes", "") or "").strip()
    if note:
        parts.append(note)
    return "; ".join(parts)


def _schedule_process_entries(project: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    """Ordered (role, process_dict) for Incoming + every pass_schedule.passes entry."""
    sch = project.get("pass_schedule") or {}
    out: List[Tuple[str, Dict[str, Any]]] = []
    incoming = sch.get("incoming_process")
    if isinstance(incoming, dict):
        inc = dict(incoming)
        kind = _normalize_kind(inc.get("kind") or "reducer", area_reduction=0.0)
        if _is_draw_kind(kind):
            kind = "reducer"
        inc["kind"] = kind
        inc["r"] = 0.0
        out.append(("incoming", inc))
    else:
        out.append(("incoming", {"kind": "reducer", "r": 0.0}))
    for p in list(sch.get("passes") or []):
        if isinstance(p, dict):
            out.append(("pass", dict(p)))
    return out


def compute_pass_die_rows(project: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    BOM detail rows for the full process schedule:

    - Incoming (row_kind=incoming)
    - Each drawing pass: Die (+ Mandrel/plug when not sink)
    - Each auxiliary process: one process row (annealing, straightener, etc.)

    Die/tool rows keep integer ``pass`` = drawing index (1-based) for inventory match
    and quotation. Auxiliary / Incoming use ``pass`` = 0 and ``schedule_index`` for order.
    Step names use ``<Type Prefix> <Step #>`` (1-based after Incoming).
    """
    in_od = float(project.get("in_od_mm", 12.0))
    in_id = float(project.get("in_id_mm", 10.0))
    method = str(project.get("drawing_method", ""))

    entries = _schedule_process_entries(project)
    draw_dicts = drawing_pass_dicts([p for role, p in entries if role == "pass"])
    traj: List[Tuple[float, float]] = [(in_od, in_id)]
    if draw_dicts:
        traj = annulus_od_id_trajectory(in_od, in_id, draw_dicts)

    rows: List[Dict[str, Any]] = []
    draw_i = 0
    cur_od, cur_id = traj[0]
    schedule_index = 0

    for role, p in entries:
        schedule_index += 1
        step_no = max(1, schedule_index - 1)
        try:
            r_raw = float(p.get("r", 0.0) or 0.0)
        except (TypeError, ValueError):
            r_raw = 0.0
        kind = _normalize_kind(p.get("kind"), area_reduction=r_raw)
        equipment = str(p.get("equipment", "") or "").strip()
        notes = _process_notes(p, kind=kind)

        if role == "incoming":
            if _is_draw_kind(kind):
                kind = "reducer"
            rows.append(
                {
                    "pass": 0,
                    "schedule_index": schedule_index,
                    "step": "Incoming",
                    "item": _kind_label(kind),
                    "kind": kind,
                    "equipment": equipment,
                    "alpha_deg": None,
                    "r": None,
                    "od_before": cur_od,
                    "id_before": cur_id,
                    "od_after": cur_od,
                    "id_after": cur_id,
                    "notes": notes,
                    "row_kind": "incoming",
                }
            )
            continue

        is_draw = (_is_draw_kind(kind) or kind == "reducer") and r_raw > 0.0
        if is_draw and draw_i + 1 < len(traj):
            od_b, id_b = traj[draw_i]
            od_a, id_a = traj[draw_i + 1]
            pass_no = draw_i + 1
            draw_i += 1
            cur_od, cur_id = od_a, id_a
            try:
                alpha = float(p.get("alpha_deg", 12.0))
            except (TypeError, ValueError):
                alpha = 12.0
            eff_kind = (
                _drawing_kind_from_method(method)
                if kind == "drawing" and _drawing_kind_from_method(method) != "drawing"
                else kind
            )
            step_label = f"{_step_prefix(eff_kind, fallback_method=method)} {step_no}"
            row_sink = _is_sink_kind(eff_kind, fallback_method=method)
            rows.append(
                {
                    "pass": pass_no,
                    "schedule_index": schedule_index,
                    "step": step_label,
                    "item": "Die",
                    "kind": eff_kind,
                    "equipment": equipment,
                    "lubricant": str(p.get("lubricant", "") or "").strip(),
                    "alpha_deg": alpha,
                    "r": r_raw,
                    "od_before": od_b,
                    "id_before": id_b,
                    "od_after": od_a,
                    "id_after": id_a,
                    "notes": notes,
                    "row_kind": "die",
                }
            )
            if not row_sink:
                rows.append(
                    {
                        "pass": pass_no,
                        "schedule_index": schedule_index,
                        "step": step_label,
                        "item": "Mandrel / plug",
                        "kind": eff_kind,
                        "equipment": equipment,
                        "alpha_deg": None,
                        "r": None,
                        "od_before": id_a,
                        "id_before": None,
                        "od_after": id_a,
                        "id_after": None,
                        "notes": "Internal tool OD ≈ tube ID after pass (nominal).",
                        "row_kind": "tool",
                    }
                )
            continue

        if not _is_aux(kind):
            kind = _normalize_kind(kind, area_reduction=0.0)
            if _is_draw_kind(kind):
                kind = "annealing"
        label = _kind_label(kind)
        step_label = f"{_step_prefix(kind)} {step_no}"
        rows.append(
            {
                "pass": 0,
                "schedule_index": schedule_index,
                "step": step_label,
                "item": label,
                "kind": kind,
                "equipment": equipment,
                "alpha_deg": None,
                "r": None,
                "od_before": cur_od,
                "id_before": cur_id,
                "od_after": cur_od,
                "id_after": cur_id,
                "notes": notes,
                "row_kind": "process",
            }
        )

    return rows


def process_bom_detail_rows(project: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Process BOM detail rows: the full schedule except annealing lines."""
    return [r for r in compute_pass_die_rows(project) if str(r.get("kind") or "") != "annealing"]


def merge_detail_into_pass_bom_payload(
    project: Dict[str, Any],
    detail_rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Attach detailed rows for JSON bundle; keep quotation `lines` from summarize."""
    from tubing_master.quotation import build_pass_bom

    base = build_pass_bom(project)
    base["version"] = 2
    base["detail_rows"] = detail_rows
    return base
