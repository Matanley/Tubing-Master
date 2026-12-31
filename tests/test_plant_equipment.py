"""Plant equipment list persistence."""

from __future__ import annotations

from tubing_master.plant_equipment import (
    add_plant_equipment,
    custom_process_key_for_label,
    custom_process_label,
    custom_process_types,
    equipment_choices_for_kind,
    equipment_known_for_kind,
    load_managed_equipment,
    load_plant_equipment,
    reset_managed_equipment,
    save_managed_equipment,
    save_plant_equipment,
)
from tubing_master.ui.add_process_dialog import (
    is_geometry_holding_process_kind,
    normalize_process_kind,
    process_kind_display_label,
)


def test_add_plant_equipment_and_choices(tmp_path, monkeypatch):
    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)

    assert not equipment_known_for_kind("drawing", "Shop Drawbench #3")
    assert add_plant_equipment("drawing", "Shop Drawbench #3") is True
    assert equipment_known_for_kind("drawing", "Shop Drawbench #3")
    assert add_plant_equipment("drawing", "Shop Drawbench #3") is False  # duplicate
    choices = equipment_choices_for_kind("drawing")
    assert "Shop Drawbench #3" in choices
    assert "Drawbench" in choices  # built-in still present

    catalog = load_plant_equipment()
    assert "Shop Drawbench #3" in catalog["drawing"]
    save_plant_equipment(catalog)
    assert path.is_file()


def test_managed_catalog_replaces_presets(tmp_path, monkeypatch):
    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)

    add_plant_equipment("annealing", "Bell furnace")
    managed = load_managed_equipment()
    assert "Bell furnace" in managed["annealing"]
    assert "Drawbench" in managed["drawing"]

    managed["drawing"] = ["Drawbench #3"]
    managed["reducer"] = ["Tube reducer", "Drawbench"]
    save_managed_equipment(managed)
    assert equipment_choices_for_kind("long_mandrel_drawing") == ["Drawbench #3"]
    assert equipment_choices_for_kind("reducer") == ["Tube reducer"]

    assert add_plant_equipment("sink_drawing", "Chain drawbench 10 t") is True
    assert equipment_choices_for_kind("floating_plug_drawing") == ["Drawbench #3", "Chain drawbench 10 t"]

    reset_managed_equipment()
    assert "Drawbench" in equipment_choices_for_kind("sink_drawing")


def test_custom_process_types(tmp_path, monkeypatch):
    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)

    key = custom_process_key_for_label("Acid Pickling", [])
    assert key == "custom_acid_pickling"
    assert custom_process_key_for_label("Acid Pickling", [key]) == "custom_acid_pickling_2"

    managed = load_managed_equipment()
    managed[key] = ["Acid tank #1"]
    save_managed_equipment(managed, [(key, "Acid Pickling")])
    assert custom_process_types() == [(key, "Acid Pickling")]
    assert equipment_choices_for_kind(key) == ["Acid tank #1"]
    assert add_plant_equipment(key, "Acid tank #2") is True
    assert equipment_choices_for_kind(key) == ["Acid tank #1", "Acid tank #2"]
    assert normalize_process_kind(key) == key
    assert is_geometry_holding_process_kind(key)
    assert process_kind_display_label(key) == "Acid Pickling"

    save_managed_equipment(load_managed_equipment(), [])
    assert custom_process_types() == []
    assert custom_process_label(key) == "Acid Pickling"  # deleted types stay readable on old schedules


def test_stock_lubricants(tmp_path, monkeypatch):
    from tubing_master.plant_equipment import (
        add_plant_equipment,
        add_plant_lubricant,
        builtin_lubricants,
        load_lubricants,
        lubricant_label,
        save_managed_equipment,
        load_managed_equipment,
    )

    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)
    assert load_lubricants() == builtin_lubricants()
    assert lubricant_label("Oil", 0.06) == "Oil (μ=0.06)"

    assert add_plant_lubricant("Castrol Iloform", 0.05)
    assert not add_plant_lubricant("castrol iloform", 0.07)  # name already in stock
    assert not add_plant_lubricant("Bad", 2.0)  # μ out of range
    assert load_lubricants()[-1] == ("Castrol Iloform", 0.05)

    # Equipment saves keep the stock lubricants.
    add_plant_equipment("annealing", "Bell furnace #9")
    assert ("Castrol Iloform", 0.05) in load_lubricants()

    save_managed_equipment(load_managed_equipment(), None, [("Only Oil", 0.08), ("only oil", 0.09)])
    assert load_lubricants() == [("Only Oil", 0.08)]


def test_protective_gases(tmp_path, monkeypatch):
    from tubing_master.plant_equipment import (
        add_plant_lubricant,
        add_plant_protective_gas,
        builtin_protective_gases,
        load_lubricants,
        load_protective_gases,
    )

    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)
    assert load_protective_gases() == builtin_protective_gases()
    assert add_plant_protective_gas("Argon + 3% H₂")
    assert not add_plant_protective_gas("argon + 3% h₂")
    assert not add_plant_protective_gas("—")
    assert load_protective_gases()[-1] == "Argon + 3% H₂"
    add_plant_lubricant("Oil X", 0.05)  # other saves keep the gas list
    assert "Argon + 3% H₂" in load_protective_gases() and ("Oil X", 0.05) in load_lubricants()


def test_equipment_and_lubricant_details(tmp_path, monkeypatch):
    from tubing_master.plant_equipment import (
        add_plant_equipment,
        add_plant_lubricant,
        details_tooltip,
        equipment_details_for,
        load_equipment_details,
        load_lubricant_details,
        load_lubricants,
        load_managed_equipment,
        save_managed_equipment,
    )

    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)
    cat = load_managed_equipment()
    cat["drawing"] = ["Drawbench #3"]
    save_managed_equipment(
        cat,
        None,
        [("Oil X", 0.05)],
        equipment_details={
            "drawing": {"drawbench #3": {"model": "DB-30", "parameters": "30 t; 60 m/min", "description": ""}},
            "annealing": {"Gone furnace": {"model": "dropped: not in the list"}},
        },
        lubricant_details={
            "oil x": {"supplier": "Castrol", "product_no": "TDN 81", "description": "Chlorine-free", "model": "ignored"}
        },
    )
    assert load_equipment_details() == {"drawing": {"drawbench #3": {"model": "DB-30", "parameters": "30 t; 60 m/min"}}}
    assert equipment_details_for("sink_drawing", "DRAWBENCH #3")["model"] == "DB-30"
    assert load_lubricant_details() == {
        "oil x": {"supplier": "Castrol", "product_no": "TDN 81", "description": "Chlorine-free"}
    }
    assert load_lubricants() == [("Oil X", 0.05)]
    assert details_tooltip({"model": "DB-30", "description": "Main bench"}) == "Model: DB-30\nDescription: Main bench"

    # Quick adds from the schedule keep the saved details.
    add_plant_equipment("annealing", "Bell furnace")
    add_plant_lubricant("Oil Y", 0.07)
    assert load_equipment_details()["drawing"]["drawbench #3"]["model"] == "DB-30"
    assert load_lubricant_details()["oil x"]["supplier"] == "Castrol"


def test_lubricant_details_migrate_old_fields(tmp_path, monkeypatch):
    import json

    from tubing_master.plant_equipment import load_lubricant_details

    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)
    path.write_text(
        json.dumps(
            {
                "_managed": True,
                "_lubricants": [
                    {"name": "Oil Z", "mu": 0.05, "model": "Iloform", "parameters": "ISO VG 46", "description": "Oil"}
                ],
            }
        ),
        encoding="utf-8",
    )
    assert load_lubricant_details() == {"oil z": {"product_no": "Iloform", "description": "Oil; ISO VG 46"}}


def test_table_column_layouts(tmp_path, monkeypatch):
    from tubing_master.plant_equipment import (
        add_plant_lubricant,
        default_table_columns,
        detail_fields,
        is_required_column,
        load_equipment_details,
        load_gas_details,
        load_managed_equipment,
        load_table_columns,
        new_custom_column_key,
        removed_builtin_columns,
        reset_managed_equipment,
        save_managed_equipment,
        save_table_columns,
    )

    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)
    assert load_table_columns("lubricants") == default_table_columns("lubricants")
    assert is_required_column("dies", "id_min_mm") and not is_required_column("dies", "material")

    key = new_custom_column_key("Max Speed", ["name", "x_max_speed"])
    assert key == "x_max_speed_2"
    # Rename Name, drop Model, add a custom column; a missing required column comes back.
    save_table_columns("equipment", [("parameters", "Capacity"), ("x_speed", "Max Speed"), ("description", "Notes")])
    cols = load_table_columns("equipment")
    assert cols == [("name", "Name"), ("parameters", "Capacity"), ("x_speed", "Max Speed"), ("description", "Notes")]
    assert removed_builtin_columns("equipment", cols) == [("model", "Model")]
    assert detail_fields("equipment") == cols[1:]

    cat = load_managed_equipment()
    cat["drawing"] = ["DB-1"]
    save_table_columns("gases", [("name", "Gas"), ("x_purity", "Purity")])
    save_managed_equipment(
        cat,
        None,
        None,
        ["Argon"],
        equipment_details={"drawing": {"db-1": {"model": "gone", "x_speed": "60 m/min", "parameters": "30 t"}}},
        gas_details={"argon": {"x_purity": "99.999%"}, "helium": {"x_purity": "dropped"}},
    )
    assert load_equipment_details() == {"drawing": {"db-1": {"parameters": "30 t", "x_speed": "60 m/min"}}}
    assert load_gas_details() == {"argon": {"x_purity": "99.999%"}}
    # Other writers keep the layouts; Restore Defaults (reset) keeps them too.
    add_plant_lubricant("Oil Q", 0.05)
    assert load_table_columns("gases") == [("name", "Gas"), ("x_purity", "Purity")]
    reset_managed_equipment()
    assert load_table_columns("equipment")[2] == ("x_speed", "Max Speed")


def test_drawing_method_names_are_saved(tmp_path, monkeypatch):
    from tubing_master.bom_detail import _kind_label, _step_prefix
    from tubing_master.plant_equipment import (
        drawing_method_display_label,
        drawing_method_step_prefix,
        load_drawing_method_names,
        load_managed_equipment,
        save_managed_equipment,
    )
    from tubing_master.ui.add_process_dialog import (
        drawing_kind_from_method,
        normalize_process_kind,
        process_kind_display_label,
        process_kind_step_prefix,
    )

    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)
    assert process_kind_display_label("sink_drawing") == "Sink Drawing"
    assert process_kind_step_prefix("sink_drawing") == "Sink"
    save_managed_equipment(
        load_managed_equipment(),
        drawing_method_names={"sink_drawing": "Hollow Draw", "floating_plug_drawing": "Floating Plug Drawing"},
    )
    assert load_drawing_method_names() == {"sink_drawing": "Hollow Draw"}
    assert drawing_method_display_label("sink_drawing") == "Hollow Draw"
    assert drawing_method_step_prefix("sink_drawing") == "Hollow Draw"
    assert process_kind_display_label("sink_drawing") == "Hollow Draw"
    assert process_kind_step_prefix("sink_drawing") == "Hollow Draw"
    assert _kind_label("sink_drawing") == "Hollow Draw"
    assert _step_prefix("sink_drawing") == "Hollow Draw"
    assert normalize_process_kind("Hollow Draw") == "sink_drawing"
    assert drawing_kind_from_method("Hollow Draw") == "sink_drawing"
    # Other writers keep the names.
    add_plant_equipment("drawing", "Shop bench")
    assert load_drawing_method_names() == {"sink_drawing": "Hollow Draw"}


def test_gas_details_default_columns(tmp_path, monkeypatch):
    from tubing_master.plant_equipment import load_gas_details, load_managed_equipment, load_table_columns, save_managed_equipment

    path = tmp_path / "plant_equipment.json"
    monkeypatch.setattr("tubing_master.plant_equipment.plant_equipment_path", lambda: path)
    assert load_table_columns("gases") == [("name", "Name"), ("description", "Description"), ("notes", "Notes")]
    save_managed_equipment(
        load_managed_equipment(), None, None, ["Argon"],
        gas_details={"argon": {"description": "Inert, 99.99 %", "notes": "Furnace B only", "model": "dropped"}},
    )
    assert load_gas_details() == {"argon": {"description": "Inert, 99.99 %", "notes": "Furnace B only"}}
