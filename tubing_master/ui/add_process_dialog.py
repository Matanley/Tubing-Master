"""Dialog to insert or edit a process row in Pass Schedule."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

DRAWING_PROCESS_KINDS: tuple[str, ...] = (
    "sink_drawing",
    "floating_plug_drawing",
    "long_mandrel_drawing",
    "fixed_plug_drawing",
    "short_mandrel_drawing",
    "tethered_plug_drawing",
    "drawing",
)

DIALOG_PROCESS_KIND_ORDER: tuple[str, ...] = (
    "reducer",
    "sink_drawing",
    "floating_plug_drawing",
    "long_mandrel_drawing",
    "fixed_plug_drawing",
    "annealing",
    "straightening",
    "sandblasting",
    "cutting",
    "cleaning",
)

PROCESS_KIND_ORDER: tuple[str, ...] = (
    "reducer",
    "drawing",
    "sink_drawing",
    "floating_plug_drawing",
    "long_mandrel_drawing",
    "fixed_plug_drawing",
    "short_mandrel_drawing",
    "tethered_plug_drawing",
    "annealing",
    "straightening",
    "sandblasting",
    "cutting",
    "cleaning",
)

PROCESS_KIND_LABELS: Dict[str, str] = {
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

PROCESS_KIND_STEP_PREFIXES: Dict[str, str] = {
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

_DRAWBENCH_PRESETS: List[str] = [
    "Drawbench",
    "Hydraulic drawbench",
    "Chain drawbench",
    "Bull block",
]

PROCESS_EQUIPMENT_PRESETS: Dict[str, List[str]] = {
    "reducer": [
        "Tube reducer",
        "Rotary swager",
        "Pointing / tagger",
        "Pilger mill (prep)",
    ],
    "drawing": list(_DRAWBENCH_PRESETS),
    "sink_drawing": list(_DRAWBENCH_PRESETS),
    "floating_plug_drawing": list(_DRAWBENCH_PRESETS),
    "long_mandrel_drawing": list(_DRAWBENCH_PRESETS),
    "fixed_plug_drawing": list(_DRAWBENCH_PRESETS),
    "short_mandrel_drawing": list(_DRAWBENCH_PRESETS),
    "tethered_plug_drawing": list(_DRAWBENCH_PRESETS),
    "annealing": [
        "Continuous annealing furnace",
        "Batch furnace",
        "Vacuum furnace",
        "Bell furnace",
    ],
    "straightening": [
        "Roll straightener",
        "Rotary straightener",
        "Two-roll straightener",
    ],
    "sandblasting": [
        "Sandblast booth",
        "Grit blast cabinet",
        "Shot blast machine",
    ],
    "cutting": [
        "Cut-off saw",
        "Abrasive cut-off machine",
        "Orbital tube cutter",
        "Laser tube cutter",
    ],
    "cleaning": [
        "Ultrasonic cleaner",
        "Degreasing tank",
        "Alkaline wash line",
        "Pickling tank",
    ],
}

_AUX_PROCESS_KINDS = frozenset(
    {"reducer", "annealing", "straightening", "sandblasting", "cutting", "cleaning"}
)
_DRAWING_KIND_SET = frozenset(DRAWING_PROCESS_KINDS)


def drawing_kind_from_method(method_text: Any) -> str:
    """Map Tubing Project Drawing Method text to canonical drawing process kind."""
    from tubing_master.plant_equipment import drawing_kind_for_plant_name

    named = drawing_kind_for_plant_name(method_text)
    if named:
        return named
    m = str(method_text or "").strip().lower()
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


def normalize_process_kind(raw: Any, *, area_reduction: float = 0.0) -> str:
    """Map saved/UI labels to canonical kind keys."""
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
    if s in PROCESS_KIND_LABELS or _is_custom_kind(s):
        return s
    from tubing_master.plant_equipment import drawing_kind_for_plant_name

    named = drawing_kind_for_plant_name(raw) or drawing_kind_for_plant_name(s.replace("_", " "))
    if named:
        return named
    if float(area_reduction or 0.0) > 0.0:
        return "drawing"
    return "drawing"


def _is_custom_kind(kind: Any) -> bool:
    from tubing_master.plant_equipment import is_custom_process_kind

    return is_custom_process_kind(kind)


def custom_process_kinds() -> List[Tuple[str, str]]:
    """Plant-defined process types ``(key, label)`` maintained on the Equipments & Consumables tab."""
    from tubing_master.plant_equipment import custom_process_types

    return custom_process_types()


def is_drawing_process_kind(kind: Any) -> bool:
    return normalize_process_kind(kind) in _DRAWING_KIND_SET


def is_auxiliary_process_kind(kind: str) -> bool:
    k = normalize_process_kind(kind)
    return k in _AUX_PROCESS_KINDS or _is_custom_kind(k)


def is_reducing_process_kind(kind: Any) -> bool:
    """Drawing methods and Reducer: steps that carry an area reduction on pass rows."""
    k = normalize_process_kind(kind)
    return k in _DRAWING_KIND_SET or k == "reducer"


def is_geometry_holding_process_kind(kind: Any) -> bool:
    """Annealing / Straightening / Sandblasting / Cutting / Cleaning and plant-defined types never change tube size."""
    k = normalize_process_kind(kind)
    return k in ("annealing", "straightening", "sandblasting", "cutting", "cleaning") or _is_custom_kind(k)


def is_sink_process_kind(kind: Any, *, fallback_method: str = "") -> bool:
    """True when the process is rodless sink drawing (no internal mandrel or plug)."""
    k = normalize_process_kind(kind)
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


def process_kind_display_label(kind: str) -> str:
    k = normalize_process_kind(kind)
    if _is_custom_kind(k):
        from tubing_master.plant_equipment import custom_process_label

        return custom_process_label(k)
    from tubing_master.plant_equipment import DRAWING_METHOD_KINDS, drawing_method_display_label

    if k in DRAWING_METHOD_KINDS:
        return drawing_method_display_label(k)
    return PROCESS_KIND_LABELS.get(k, k.replace("_", " ").title())


def process_kind_step_prefix(kind: str, *, fallback_method: str = "") -> str:
    """Short prefix for Pass Schedule row labels (e.g. ``Sink 1``, ``Floating Plug 2``, ``Annealing 3``)."""
    k = normalize_process_kind(kind)
    if k == "drawing" and fallback_method:
        mapped = drawing_kind_from_method(fallback_method)
        if mapped != "drawing":
            k = mapped
    if _is_custom_kind(k):
        return process_kind_display_label(k)
    from tubing_master.plant_equipment import DRAWING_METHOD_KINDS, drawing_method_step_prefix

    if k in DRAWING_METHOD_KINDS:
        return drawing_method_step_prefix(k)
    return PROCESS_KIND_STEP_PREFIXES.get(k, PROCESS_KIND_LABELS.get(k, k.title()))


class AddProcessDialog(QDialog):
    """Choose process type, equipment, and type-specific parameters for a schedule row."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        default_kind: str = "annealing",
        default_temp_c: int = 650,
        default_time_min: int = 45,
        title: str = "Add process",
        initial: Dict[str, Any] | None = None,
        allowed_kinds: tuple[str, ...] | None = None,
        default_drawing_method: str = "",
        default_area_reduction: float = 0.10,
        incoming: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        self._result: Optional[Dict[str, Any]] = None
        self._initial = dict(initial or {})
        self._default_drawing_method = str(default_drawing_method or "")
        self._default_area_reduction = float(default_area_reduction)
        self._incoming = bool(incoming)
        self._allowed = (
            tuple(allowed_kinds)
            if allowed_kinds
            else DIALOG_PROCESS_KIND_ORDER + tuple(k for k, _label in custom_process_kinds())
        )

        root = QVBoxLayout(self)
        intro = QLabel(
            "Choose process type, equipment, and parameters. Drawing methods and Reducer change "
            "tube size and carry forward to the following passes (Annealing rows are skipped); "
            "Annealing / Straightening / Sandblasting / Cutting / Cleaning and plant-defined types keep geometry. "
            "Add process types on the Equipments & Consumables tab."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #334155; font-size: 11px;")
        root.addWidget(intro)

        form = QFormLayout()
        self.kind_combo = QComboBox()
        for key in self._allowed:
            if key in PROCESS_KIND_LABELS or _is_custom_kind(key):
                self.kind_combo.addItem(process_kind_display_label(key), key)
        start_kind = normalize_process_kind(
            self._initial.get("kind") or default_kind,
            area_reduction=float(self._initial.get("r", 0) or 0),
        )
        # Older schedules may still use a drawing method that is no longer offered.
        if start_kind in PROCESS_KIND_LABELS and self.kind_combo.findData(start_kind) < 0:
            self.kind_combo.addItem(process_kind_display_label(start_kind), start_kind)
        if start_kind == "drawing" and self.kind_combo.findData("drawing") < 0:
            mapped = drawing_kind_from_method(self._default_drawing_method)
            start_kind = mapped if mapped != "drawing" else "sink_drawing"
        idx = self.kind_combo.findData(start_kind)
        if idx < 0:
            fb = normalize_process_kind(default_kind)
            if fb == "drawing" and self.kind_combo.findData("drawing") < 0:
                fb = drawing_kind_from_method(self._default_drawing_method)
            idx = self.kind_combo.findData(fb)
        self.kind_combo.setCurrentIndex(idx if idx >= 0 else 0)
        form.addRow("Process type", self.kind_combo)

        self.equipment_combo = QComboBox()
        self.equipment_combo.setEditable(True)
        self.equipment_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.equipment_combo.setToolTip(
            "Type a name or pick from the plant list. New names can be saved to the plant equipment list."
        )
        form.addRow("Equipment", self.equipment_combo)
        eq_hint = QLabel("Type freely; if the name is new you will be asked to save it to the plant list.")
        eq_hint.setWordWrap(True)
        eq_hint.setStyleSheet("color: #64748b; font-size: 10px;")
        form.addRow("", eq_hint)
        root.addLayout(form)

        self._stack = QStackedWidget()
        self._page_drawing = self._build_drawing_page()
        self._page_annealing = self._build_annealing_page(default_temp_c, default_time_min)
        self._page_params = self._build_params_page()
        self._stack.addWidget(self._page_drawing)
        self._stack.addWidget(self._page_annealing)
        self._stack.addWidget(self._page_params)
        root.addWidget(self._stack)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self.kind_combo.currentIndexChanged.connect(self._on_kind_changed)
        self._apply_initial_values()
        self._on_kind_changed()
        # Re-apply equipment/notes after kind change cleared presets.
        self._apply_initial_values(equipment_only=True)

    def _apply_initial_values(self, *, equipment_only: bool = False) -> None:
        src = self._initial
        if not src:
            return
        eq = str(src.get("equipment", "") or "").strip()
        if eq:
            if self.equipment_combo.findText(eq) < 0:
                self.equipment_combo.setEditText(eq)
            else:
                self.equipment_combo.setCurrentText(eq)
        if equipment_only:
            return
        try:
            r_val = float(src.get("r", self.draw_r.value()) or 0.0)
            if r_val > 0:
                self.draw_r.setValue(r_val)
            a_val = float(src.get("alpha_deg", self.draw_alpha.value()) or 0.0)
            if a_val > 0:
                self.draw_alpha.setValue(a_val)
        except (TypeError, ValueError):
            pass
        try:
            mu_val = float(src.get("mu", 0.0) or 0.0)
        except (TypeError, ValueError):
            mu_val = 0.0
        if mu_val > 0:
            self._select_lubricant(str(src.get("lubricant", "") or ""), mu_val)
        notes = str(src.get("notes", "") or "")
        self.draw_notes.setText(notes)
        self.ann_notes.setText(notes)
        self.aux_notes.setText(notes)
        self.aux_params.setText("")
        if src.get("temperature") not in (None, ""):
            try:
                self.ann_temp.setValue(int(round(float(src["temperature"]))))
            except (TypeError, ValueError):
                pass
        if src.get("time") not in (None, ""):
            try:
                self.ann_time.setValue(int(round(float(src["time"]))))
            except (TypeError, ValueError):
                pass
        gas = str(src.get("protective_gas", "") or "").strip()
        if gas:
            gi = self.ann_gas.findText(gas)
            if gi >= 0:
                self.ann_gas.setCurrentIndex(gi)
            else:
                self.ann_gas.insertItem(1, gas)
                self.ann_gas.setCurrentIndex(1)

    def _select_lubricant(self, name: str, mu: float) -> None:
        """Pick the stock lubricant matching ``name`` and μ (or the first with that μ); else add it."""
        from tubing_master.plant_equipment import lubricant_label

        cb = self.draw_lubricant
        key = name.strip().lower()
        for i in range(cb.count()):
            n, m = cb.itemData(i)
            if abs(m - mu) < 1e-5 and (not key or n.lower() == key):
                cb.setCurrentIndex(i)
                return
        cb.insertItem(0, lubricant_label(name, mu), (name.strip(), float(mu)))
        cb.setCurrentIndex(0)

    def _build_drawing_page(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        self.draw_r = QDoubleSpinBox()
        self.draw_r.setRange(0.001, 0.999)
        self.draw_r.setDecimals(4)
        self.draw_r.setSingleStep(0.01)
        self.draw_r.setValue(max(0.001, min(0.999, self._default_area_reduction)))
        form.addRow("Area reduction r", self.draw_r)

        self.draw_alpha = QDoubleSpinBox()
        self.draw_alpha.setRange(1.0, 45.0)
        self.draw_alpha.setDecimals(1)
        self.draw_alpha.setSuffix(" °")
        self.draw_alpha.setValue(12.0)
        form.addRow("Semi-die angle", self.draw_alpha)

        from tubing_master.plant_equipment import load_lubricants, lubricant_label

        self.draw_lubricant = QComboBox()
        for name, mu in load_lubricants():
            self.draw_lubricant.addItem(lubricant_label(name, mu), (name, float(mu)))
        self.draw_lubricant.setToolTip("Lubricants in stock (maintained on the Equipments & Consumables tab).")
        self._select_lubricant("", 0.06)
        form.addRow("Lubricant", self.draw_lubricant)

        self.draw_notes = QLineEdit()
        self.draw_notes.setPlaceholderText("Optional notes")
        form.addRow("Notes", self.draw_notes)
        return w

    def _build_annealing_page(self, default_temp_c: int, default_time_min: int) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        self.ann_temp = QSpinBox()
        self.ann_temp.setRange(50, 1300)
        self.ann_temp.setSuffix(" °C")
        self.ann_temp.setValue(int(default_temp_c))
        form.addRow("Temperature", self.ann_temp)

        self.ann_time = QSpinBox()
        self.ann_time.setRange(0, 1440)
        self.ann_time.setSuffix(" min")
        self.ann_time.setValue(int(default_time_min))
        form.addRow("Hold time", self.ann_time)

        from tubing_master.plant_equipment import load_protective_gases

        self.ann_gas = QComboBox()
        self.ann_gas.addItem("—")
        for lab in load_protective_gases():
            self.ann_gas.addItem(lab)
        form.addRow("Protective gas", self.ann_gas)

        self.ann_notes = QLineEdit()
        self.ann_notes.setPlaceholderText("Optional notes")
        form.addRow("Notes", self.ann_notes)
        return w

    def _build_params_page(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        self.aux_params = QLineEdit()
        self.aux_params.setPlaceholderText(
            "e.g. pressure, media, roll count, line speed — stored in Notes"
        )
        form.addRow("Process parameters", self.aux_params)
        self.aux_notes = QLineEdit()
        self.aux_notes.setPlaceholderText("Optional extra notes")
        form.addRow("Notes", self.aux_notes)
        return w

    def _current_kind(self) -> str:
        data = self.kind_combo.currentData()
        return normalize_process_kind(data or "drawing")

    def _kind_uses_reduction_page(self, kind: str) -> bool:
        if is_drawing_process_kind(kind):
            return True
        return kind == "reducer" and not self._incoming

    def _on_kind_changed(self) -> None:
        from tubing_master.plant_equipment import equipment_choices_for_kind

        kind = self._current_kind()
        choices = equipment_choices_for_kind(kind)
        current = self.equipment_combo.currentText().strip()
        self.equipment_combo.blockSignals(True)
        self.equipment_combo.clear()
        for p in choices:
            self.equipment_combo.addItem(p)
        if current and current in choices:
            self.equipment_combo.setCurrentText(current)
        elif choices:
            self.equipment_combo.setCurrentIndex(0)
        elif current:
            self.equipment_combo.setEditText(current)
        self.equipment_combo.blockSignals(False)

        if self._kind_uses_reduction_page(kind):
            self._stack.setCurrentWidget(self._page_drawing)
        elif kind == "annealing":
            self._stack.setCurrentWidget(self._page_annealing)
        else:
            hints = {
                "reducer": "Reducer parameters (point length, reduction %, …)",
                "straightening": "Straightening parameters (rolls, speed, …)",
                "sandblasting": "Sandblasting parameters (pressure, media, …)",
                "cutting": "Cutting parameters (cut length, pieces, deburring, …)",
                "cleaning": "Cleaning parameters (agent, bath temperature, time, …)",
            }
            self.aux_params.setPlaceholderText(hints.get(kind, "Process parameters"))
            self._stack.setCurrentWidget(self._page_params)

    def _maybe_save_equipment_to_plant(self, kind: str, equipment: str) -> None:
        from tubing_master.plant_equipment import add_plant_equipment, equipment_known_for_kind

        name = (equipment or "").strip()
        if not name or equipment_known_for_kind(kind, name):
            return
        reply = QMessageBox.question(
            self,
            "Save equipment to plant list?",
            f'“{name}” is not in the plant equipment list for '
            f"{process_kind_display_label(kind)}.\n\n"
            "Plants usually keep a limited equipment set. Save this name to the list "
            "so it appears next time?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if reply == QMessageBox.StandardButton.Yes:
            add_plant_equipment(kind, name)

    def _on_accept(self) -> None:
        kind = self._current_kind()
        equipment = self.equipment_combo.currentText().strip()
        self._maybe_save_equipment_to_plant(kind, equipment)
        if self._kind_uses_reduction_page(kind):
            self._result = {
                "kind": kind,
                "r": float(self.draw_r.value()),
                "alpha_deg": float(self.draw_alpha.value()),
                "mu": float(self.draw_lubricant.currentData()[1]),
                "lubricant": str(self.draw_lubricant.currentData()[0]),
                "equipment": equipment,
                "notes": self.draw_notes.text().strip(),
                "temperature": "",
                "time": "",
                "protective_gas": "",
            }
        elif kind == "annealing":
            gas = self.ann_gas.currentText().strip()
            self._result = {
                "kind": kind,
                "r": 0.0,
                "alpha_deg": 0.0,
                "mu": 0.0,
                "equipment": equipment,
                "notes": self.ann_notes.text().strip(),
                "temperature": str(self.ann_temp.value()),
                "time": str(self.ann_time.value()),
                "protective_gas": "" if gas == "—" else gas,
            }
        else:
            params = self.aux_params.text().strip()
            notes = self.aux_notes.text().strip()
            if params and notes:
                notes_out = f"{params}; {notes}"
            else:
                notes_out = params or notes
            self._result = {
                "kind": kind,
                "r": 0.0,
                "alpha_deg": 0.0,
                "mu": 0.0,
                "equipment": equipment,
                "notes": notes_out,
                "temperature": "",
                "time": "",
                "protective_gas": "",
            }
        self.accept()

    def result_process(self) -> Optional[Dict[str, Any]]:
        return dict(self._result) if self._result else None


def run_add_process_dialog(
    parent: QWidget | None,
    *,
    default_kind: str = "annealing",
    default_temp_c: int = 650,
    default_time_min: int = 45,
    title: str = "Add process",
    initial: Dict[str, Any] | None = None,
    allowed_kinds: tuple[str, ...] | None = None,
    default_drawing_method: str = "",
    default_area_reduction: float = 0.10,
    incoming: bool = False,
) -> Tuple[Optional[Dict[str, Any]], bool]:
    dlg = AddProcessDialog(
        parent,
        default_kind=default_kind,
        default_temp_c=default_temp_c,
        default_time_min=default_time_min,
        title=title,
        initial=initial,
        allowed_kinds=allowed_kinds,
        default_drawing_method=default_drawing_method,
        default_area_reduction=default_area_reduction,
        incoming=incoming,
    )
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return None, False
    return dlg.result_process(), True
