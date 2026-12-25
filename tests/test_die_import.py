from __future__ import annotations

import pytest
from openpyxl import Workbook

from tubing_master.die_import import read_dies_from_excel, write_die_import_template


def test_template_round_trip(tmp_path):
    path = tmp_path / "t.xlsx"
    write_die_import_template(path)
    records, warnings = read_dies_from_excel(path)
    assert warnings == []
    assert records == [
        {
            "name": "Die D-25",
            "alpha_deg": 12.0,
            "id_min_mm": 24.0,
            "id_max_mm": 26.0,
            "die_od_mm": 40.0,
            "bearing_length_mm": 3.0,
            "material": "Tungsten carbide",
            "supplier": "Supplier name",
            "part_no": "WC-2425",
            "in_stock": True,
            "quantity": 2,
            "notes": "Example row — replace or delete",
        }
    ]


def test_aliases_title_rows_and_bad_values(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.append(["Plant die list 2026"])  # title above the header row
    ws.append([])
    ws.append(["Die Code", "Angle [°]", "Min OD", "Max OD", "Qty", "Vendor", "Available", "Remarks"])
    ws.append(["A1", "10°", 30, 20, 3, "Acme", "no", ""])
    ws.append([None, None, None, None, None, None, None, None])
    ws.append(["A2", "abc", 12.5, 14, None, None, 1, "spare"])
    ws.append([None, None, None, None, None, None, None, "orphan note"])
    path = tmp_path / "dies.xlsx"
    wb.save(path)
    records, warnings = read_dies_from_excel(path)
    assert [r["name"] for r in records] == ["A1", "A2"]
    a1, a2 = records
    assert (a1["alpha_deg"], a1["id_min_mm"], a1["id_max_mm"]) == (10.0, 20.0, 30.0)
    assert a1["quantity"] == 3 and a1["supplier"] == "Acme" and a1["in_stock"] is False
    assert "alpha_deg" not in a2 and a2["in_stock"] is True and a2["notes"] == "spare"
    assert any("swapped" in w for w in warnings) and any("row 6" in w for w in warnings)


def test_no_header_row(tmp_path):
    wb = Workbook()
    wb.active.append(["foo", "bar"])
    path = tmp_path / "x.xlsx"
    wb.save(path)
    with pytest.raises(ValueError):
        read_dies_from_excel(path)


def test_die_bore_matching_and_nearest():
    from tubing_master.die_inventory import (
        area_reduction_for_exit_od,
        die_size_mm,
        match_die_for_pass,
        nearest_dies,
        normalize_die_records,
    )

    # Older files stored od_min_mm / od_max_mm; they are read as the ID band.
    legacy = normalize_die_records([{"name": "Old", "od_min_mm": 20.02, "od_max_mm": 20.0}])[0]
    assert (legacy["id_min_mm"], legacy["id_max_mm"]) == (20.0, 20.02)
    assert abs(die_size_mm(legacy) - 20.01) < 1e-12

    inv = [
        {"id": str(i), "name": f"D{i}", "id_min_mm": s, "id_max_mm": s, "alpha_deg": 12.0, "in_stock": i != 2}
        for i, s in enumerate((18.0, 19.5, 20.1, 20.4, 21.0, 25.0, 19.0))
    ]
    near = [d["name"] for d in nearest_dies(20.0, inv)]
    assert near == ["D2", "D3", "D1", "D4", "D6"]

    r = area_reduction_for_exit_od(22.0, 20.1)
    assert abs(22.0 * (1 - r) ** 0.5 - 20.1) < 1e-12
    assert area_reduction_for_exit_od(20.0, 20.1) is None

    die, status = match_die_for_pass(12.0, 20.4, inv)
    assert die["name"] == "D3" and status == "available"
    assert match_die_for_pass(12.0, 20.2, inv) == (None, "none")


def test_import_die_od_material_supplier_part_no(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.append(["Die", "ID", "Outer diameter (mm)", "Die material", "Vendor", "Model"])
    ws.append(["A1", 12.5, 38, "PCD", "Acme", "PCD-125"])
    path = tmp_path / "d.xlsx"
    wb.save(path)
    (rec,), warnings = read_dies_from_excel(path)
    assert warnings == []
    assert rec["name"] == "A1" or rec.get("name") == "A1"
    assert (rec["die_od_mm"], rec["material"], rec["supplier"], rec["part_no"]) == (38.0, "PCD", "Acme", "PCD-125")


def test_import_uses_plant_column_names(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.append(["Die code", "Bore min", "Bore max", "Coating", "Hardness"])
    ws.append(["K1", 10.0, 10.02, "TiN", "HV 1800"])
    path = tmp_path / "c.xlsx"
    wb.save(path)
    labels = {"Die code": "name", "Coating": "x_coating", "Hardness": "x_hardness"}
    (rec,), warnings = read_dies_from_excel(path, labels)
    assert warnings == []
    assert rec["name"] == "K1" and rec["id_min_mm"] == 10.0
    assert rec["custom"] == {"x_coating": "TiN", "x_hardness": "HV 1800"}

    out = tmp_path / "tpl.xlsx"
    write_die_import_template(out, [("name", "Die code"), ("id_min_mm", "Bore min"), ("x_coating", "Coating")])
    from openpyxl import load_workbook

    header = [c.value for c in load_workbook(out).active[1]]
    assert header == ["Die code", "Bore min", "Coating"]
