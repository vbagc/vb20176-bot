"""
VB20176 — Activities Seed Script
Reads both Excel files and inserts all TASK rows into Supabase activities table.

Run AFTER: 01_schema.sql, 02_seed_coach_master.sql, 03_seed_sections.sql

Usage:
    pip install supabase openpyxl python-dotenv
    python seed_activities.py

Place this script in: vb20176_bot/database/
Excel files expected at: ../../  (two levels up, i.e. the project folder)
"""

import os
import re
import json
from pathlib import Path
from dotenv import load_dotenv
import openpyxl
from supabase import create_client, Client

# ── Config ────────────────────────────────────────────────────
load_dotenv(Path(__file__).parent.parent / ".env")

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SERVICE_KEY"]   # use SERVICE key for seed — not anon

PROJECT_ROOT = Path(__file__).parent.parent.parent   # = "9m telegram bot" folder
ELEC_FILE    = PROJECT_ROOT / "9M_Electrical_Schedule.xlsx"
MECH_FILE    = PROJECT_ROOT / "9M_Mechanical_Schedule.xlsx"

# ── Supabase client ───────────────────────────────────────────
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ── Multi-param activities (special JSONB structure) ──────────
MULTI_PARAM = {
    # Electrical row 31 — Coolant Analysis
    "coolant_analysis": [
        {"param": "pH",     "unit": "pH",  "min": 7.2,  "max": 9.0},
        {"param": "TDS",    "unit": "ppm", "min": None, "max": 1900.0},
        {"param": "Glycol", "unit": "%",   "min": None, "max": None},
    ],
    # Mechanical row 137 — Brake System Pressures
    "brake_pressures": [
        {"param": "MR Pressure",    "unit": "bar", "min": 8.0,  "max": 10.0},
        {"param": "BP Pressure",    "unit": "bar", "min": 5.0,  "max": 5.0},
        {"param": "BC/AR Pressure", "unit": "bar", "min": 8.0,  "max": 10.0},
    ],
}

# ── Helpers ───────────────────────────────────────────────────
def parse_coaches(coaches_str: str) -> list:
    """'C2, C4, C5' → ['C2', 'C4', 'C5']"""
    if not coaches_str:
        return []
    return [c.strip() for c in str(coaches_str).split(",") if c.strip()]

def parse_types(types_str: str) -> list:
    """'MC1, MC2' → ['MC1', 'MC2']"""
    if not types_str:
        return []
    return [t.strip() for t in str(types_str).split(",") if t.strip()]

def parse_units(basic_units_str: str) -> list:
    """'BU1, BU2' → ['BU1', 'BU2']"""
    if not basic_units_str:
        return []
    return [u.strip() for u in str(basic_units_str).split(",") if u.strip()]

def safe_decimal(val):
    """Convert cell value to float or None."""
    if val is None or str(val).strip() == "":
        return None
    try:
        return float(str(val).replace(",", ".").strip())
    except (ValueError, TypeError):
        return None

def determine_activity_type(value_required: bool, input_type: str) -> str:
    if not value_required:
        return "boolean"
    if input_type and "Number" in str(input_type):
        return "measurement"
    if input_type and "Pass" in str(input_type):
        return "pass_fail"
    return "boolean"

def is_multi_param_activity(desc: str, form_title: str) -> str | None:
    """Returns key into MULTI_PARAM dict if this is a multi-param activity."""
    if desc and ("pH test" in desc or "glycol" in desc.lower() or "TDS" in desc):
        return "coolant_analysis"
    if desc and ("MR Pressure" in desc or "BC/AR pressure" in desc):
        return "brake_pressures"
    return None

def get_section_id(schedule_type: str, section_no: str, section_cache: dict) -> int | None:
    key = (schedule_type, section_no)
    if key in section_cache:
        return section_cache[key]
    result = supabase.table("schedule_sections") \
        .select("section_id") \
        .eq("schedule_type", schedule_type) \
        .eq("section_no", section_no) \
        .single() \
        .execute()
    if result.data:
        section_cache[key] = result.data["section_id"]
        return result.data["section_id"]
    print(f"  ⚠ Section not found: {schedule_type} / {section_no}")
    return None

def extract_section_no_from_col_a(val) -> str | None:
    """Extract section number from col A text of PARENT SECTION rows."""
    if val is None:
        return None
    s = str(val).strip()
    # "33A Name", "6 — Name", "1 | Name", "3.0 Name", "12 Name"
    for pattern in [
        r'^(\d+[A-Z])\s',
        r'^(\d+)\s*[|—]',
        r'^(\d+\.0)\b',
        r'^(\d+)\s+\S',
    ]:
        m = re.match(pattern, s)
        if m:
            return m.group(1).replace(".0", "")
    return None


# ── Process Electrical Schedule ───────────────────────────────
def seed_electrical():
    print("\n" + "="*60)
    print("SEEDING ELECTRICAL SCHEDULE")
    print("="*60)

    wb = openpyxl.load_workbook(ELEC_FILE)
    ws = wb.active

    # Columns (1-indexed):
    # 1=Item No, 2=Description, 3=Remarks, 4=TYPE, 5=Coach Type,
    # 6=Six-Digit No, 7=Commercial No, 8=Basic Unit,
    # 9=Value Required, 10=Form Title, 11=Unit, 12=Min, 13=Max,
    # 14=Input Type, 15=Form Spec

    section_cache = {}
    current_section_no = None
    inserted = 0
    skipped  = 0
    seq      = 0

    for r in range(1, ws.max_row + 1):
        row_type = str(ws.cell(r, 4).value or "").strip()

        # Track current parent section
        if row_type == "PARENT SECTION":
            sec_no = extract_section_no_from_col_a(ws.cell(r, 1).value)
            if sec_no:
                current_section_no = sec_no

        if row_type != "TASK":
            continue

        seq += 1
        desc         = str(ws.cell(r, 2).value or "").strip()
        remarks      = str(ws.cell(r, 3).value or "").strip() or None
        coach_type   = str(ws.cell(r, 5).value or "").strip()
        coaches_str  = str(ws.cell(r, 7).value or "").strip()   # Commercial No
        basic_units  = str(ws.cell(r, 8).value or "").strip()
        val_req_str  = str(ws.cell(r, 9).value or "").strip()
        form_title   = str(ws.cell(r, 10).value or "").strip() or None
        unit         = str(ws.cell(r, 11).value or "").strip() or None
        min_val      = safe_decimal(ws.cell(r, 12).value)
        max_val      = safe_decimal(ws.cell(r, 13).value)
        input_type   = str(ws.cell(r, 14).value or "").strip() or None
        form_spec    = str(ws.cell(r, 15).value or "").strip() or None
        item_no      = str(ws.cell(r, 1).value or "").strip() or None

        if not desc:
            skipped += 1
            continue

        value_required = val_req_str == "Yes"
        activity_type  = determine_activity_type(value_required, input_type)
        eligible_coaches = parse_coaches(coaches_str)
        eligible_types   = parse_types(coach_type)
        basic_units_list = parse_units(basic_units)

        # Section ID
        section_id = None
        if current_section_no:
            section_id = get_section_id("electrical", current_section_no, section_cache)

        # Multi-param check
        mp_key = is_multi_param_activity(desc, form_title or "")
        measurement_parameters = MULTI_PARAM.get(mp_key) if mp_key else None

        row_data = {
            "schedule_type":           "electrical",
            "section_id":              section_id,
            "item_no":                 item_no,
            "activity_description":    desc,
            "remarks_notes":           remarks,
            "activity_type":           activity_type,
            "value_required":          value_required,
            "form_title":              form_title,
            "input_type":              input_type,
            "unit":                    unit,
            "min_value":               min_val,
            "max_value":               max_val,
            "measurement_parameters":  measurement_parameters,
            "eligible_coaches":        eligible_coaches,
            "eligible_coach_types":    eligible_types,
            "basic_units":             basic_units_list,
            "sequence_no":             seq,
            "form_spec":               form_spec,
            "is_active":               True,
        }

        result = supabase.table("activities").insert(row_data).execute()
        if result.data:
            inserted += 1
            if inserted % 50 == 0:
                print(f"  ... {inserted} electrical activities inserted")
        else:
            print(f"  ✗ Row {r} insert failed: {result}")
            skipped += 1

    print(f"\n✅ Electrical: {inserted} inserted, {skipped} skipped")
    return inserted


# ── Process Mechanical Schedule ───────────────────────────────
def seed_mechanical():
    print("\n" + "="*60)
    print("SEEDING MECHANICAL SCHEDULE")
    print("="*60)

    wb = openpyxl.load_workbook(MECH_FILE)
    ws = wb.active

    # Columns (1-indexed):
    # 1=Seq No, 2=Item Ref, 3=Description, 4=Schedule, 5=Remarks,
    # 6=TYPE, 7=Coach Type, 8=Six-Digit No, 9=Commercial No, 10=Basic Unit,
    # 11=Value Required, 12=Form Title, 13=Unit, 14=Min, 15=Max,
    # 16=Input Type, 17=Form Spec

    section_cache = {}
    current_section_no = None
    inserted = 0
    skipped  = 0
    seq      = 0

    for r in range(1, ws.max_row + 1):
        row_type = str(ws.cell(r, 6).value or "").strip()

        if row_type == "PARENT SECTION":
            sec_no = extract_section_no_from_col_a(ws.cell(r, 1).value)
            if sec_no:
                current_section_no = sec_no

        if row_type != "TASK":
            continue

        seq += 1
        item_no     = str(ws.cell(r, 1).value or "").strip() or None
        desc        = str(ws.cell(r, 3).value or "").strip()
        remarks     = str(ws.cell(r, 5).value or "").strip() or None
        coach_type  = str(ws.cell(r, 7).value or "").strip()
        coaches_str = str(ws.cell(r, 9).value or "").strip()   # Commercial No
        basic_units = str(ws.cell(r, 10).value or "").strip()
        val_req_str = str(ws.cell(r, 11).value or "").strip()
        form_title  = str(ws.cell(r, 12).value or "").strip() or None
        unit        = str(ws.cell(r, 13).value or "").strip() or None
        min_val     = safe_decimal(ws.cell(r, 14).value)
        max_val     = safe_decimal(ws.cell(r, 15).value)
        input_type  = str(ws.cell(r, 16).value or "").strip() or None
        form_spec   = str(ws.cell(r, 17).value or "").strip() or None

        if not desc:
            skipped += 1
            continue

        value_required   = val_req_str == "Yes"
        activity_type    = determine_activity_type(value_required, input_type)
        eligible_coaches = parse_coaches(coaches_str)
        eligible_types   = parse_types(coach_type)
        basic_units_list = parse_units(basic_units)

        section_id = None
        if current_section_no:
            section_id = get_section_id("mechanical", current_section_no, section_cache)

        mp_key = is_multi_param_activity(desc, form_title or "")
        measurement_parameters = MULTI_PARAM.get(mp_key) if mp_key else None

        row_data = {
            "schedule_type":           "mechanical",
            "section_id":              section_id,
            "item_no":                 item_no,
            "activity_description":    desc,
            "remarks_notes":           remarks,
            "activity_type":           activity_type,
            "value_required":          value_required,
            "form_title":              form_title,
            "input_type":              input_type,
            "unit":                    unit,
            "min_value":               min_val,
            "max_value":               max_val,
            "measurement_parameters":  measurement_parameters,
            "eligible_coaches":        eligible_coaches,
            "eligible_coach_types":    eligible_types,
            "basic_units":             basic_units_list,
            "sequence_no":             seq,
            "form_spec":               form_spec,
            "is_active":               True,
        }

        result = supabase.table("activities").insert(row_data).execute()
        if result.data:
            inserted += 1
            if inserted % 50 == 0:
                print(f"  ... {inserted} mechanical activities inserted")
        else:
            print(f"  ✗ Row {r} insert failed: {result}")
            skipped += 1

    print(f"\n✅ Mechanical: {inserted} inserted, {skipped} skipped")
    return inserted


# ── Update coach_progress totals ──────────────────────────────
def refresh_all_coach_progress():
    print("\n" + "="*60)
    print("REFRESHING COACH PROGRESS")
    print("="*60)

    coaches = supabase.table("coach_master").select("coach_no").execute()
    for row in coaches.data:
        coach = row["coach_no"]
        # Count eligible activities for this coach
        count_result = supabase.table("activities") \
            .select("activity_id", count="exact") \
            .contains("eligible_coaches", [coach]) \
            .eq("is_active", True) \
            .execute()
        total = count_result.count or 0

        supabase.table("coach_progress").upsert({
            "coach_no":         coach,
            "total_activities": total,
            "completed":        0,
            "pending":          total,
            "flagged":          0,
            "completion_pct":   0.00,
        }).execute()
        print(f"  {coach}: {total} eligible activities")

    print("✅ coach_progress initialized")


# ── Verify ────────────────────────────────────────────────────
def verify():
    print("\n" + "="*60)
    print("VERIFICATION")
    print("="*60)

    total = supabase.table("activities").select("activity_id", count="exact").execute()
    elec  = supabase.table("activities").select("activity_id", count="exact").eq("schedule_type", "electrical").execute()
    mech  = supabase.table("activities").select("activity_id", count="exact").eq("schedule_type", "mechanical").execute()
    meas  = supabase.table("activities").select("activity_id", count="exact").eq("value_required", True).execute()

    print(f"  Total activities : {total.count}")
    print(f"  Electrical       : {elec.count}  (expected: 674)")
    print(f"  Mechanical       : {mech.count}  (expected: 367)")
    print(f"  Measurement (Yes): {meas.count}  (expected: 41)")

    if total.count == 1041:
        print("\n✅ All 1,041 activities seeded correctly!")
    else:
        print(f"\n⚠️  Expected 1041, got {total.count} — check skipped rows above")


# ── Main ──────────────────────────────────────────────────────
if __name__ == "__main__":
    print("VB20176 — Activities Seed Script")
    print(f"Electrical file : {ELEC_FILE}")
    print(f"Mechanical file : {MECH_FILE}")
    print(f"Supabase URL    : {SUPABASE_URL}")

    # Check files exist
    if not ELEC_FILE.exists():
        print(f"\n✗ File not found: {ELEC_FILE}")
        exit(1)
    if not MECH_FILE.exists():
        print(f"\n✗ File not found: {MECH_FILE}")
        exit(1)

    e_count = seed_electrical()
    m_count = seed_mechanical()
    refresh_all_coach_progress()
    verify()

    print(f"\n{'='*60}")
    print(f"DONE — {e_count + m_count} total activities inserted")
    print(f"{'='*60}")
    print("\nNext steps:")
    print("  1. Check Supabase dashboard → Table Editor → activities")
    print("  2. Run Phase 2 — Python bot setup")
