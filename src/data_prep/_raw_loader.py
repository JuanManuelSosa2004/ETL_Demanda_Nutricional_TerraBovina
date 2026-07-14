"""Parser for the raw Kenya "Activity data" workbook.

The public dataset ships as a single multi-sheet .xlsx (the "Feedbasket
Information" file is a separate download and is intentionally never touched
here). Animal performance (live weight, BCS, physiological status) lives in
one sheet per age/sex category ("FEMALES >2yrs", "HEIFERS 1-2yrs",
"YMales 1-2yrs", "MALES >2yrs", "CALVES <1yr"), each in wide format with one
column-block per ~3-month monitoring period (Dec2016-Feb2017, Mar-May2017,
Jun-Aug2017, Sep-Nov2017). DMI lives in a parallel "EF <category>" sheet,
keyed by the same ANIMAL_ID and the same left-to-right period order.

`load_raw_activity_long` reshapes both sheet families into a single
long-format table (one row per animal per monitoring period) by unpivoting
columns and joining on animal id + period position. No values are dropped,
imputed, renamed, or range-checked here -- that happens in clean.py and
category_mapping.py. The only "cleaning-adjacent" step taken is skipping
stray repeated header rows that the source spreadsheet has pasted mid-sheet
(verified by inspecting the raw file: e.g. row 513 of "FEMALES >2yrs" is a
second copy of the header row, not data).
"""
import re
from pathlib import Path

import openpyxl
import pandas as pd

RAW_XLSX = Path(__file__).resolve().parents[2] / "data" / "raw" / \
    "Tier 2 Enteric Methane Emission Data_Bomet_Kenya_2016 to 2018.xlsx"

# (live-weight/BCS sheet, DMI sheet, raw Kenya category label as used in the source)
CATEGORY_SHEETS = [
    ("FEMALES >2yrs", "EF Females", "Adult females (>2 years)"),
    ("HEIFERS 1-2yrs", "EF Heifers", "Heifers (1-2 years)"),
    ("YMales 1-2yrs", "EF YMales", "Young Males (1-2 years)"),
    ("MALES >2yrs", "EF Males", "Adult males (>2 years)"),
    ("CALVES <1yr", "EF Calves", "Calves (<1 year, both sexes)"),
]

PERIOD_LABELS = {
    1: "2016-12-01 to 2017-02-28",
    2: "2017-03-01 to 2017-05-31",
    3: "2017-06-01 to 2017-08-31",
    4: "2017-09-01 to 2017-11-30",
}


def _norm(x):
    if x is None:
        return ""
    return re.sub(r"\s+", " ", str(x)).strip().upper()


def _parse_lw_sheet(ws):
    """Unpivot a category's live-weight/BCS/status sheet into one row per animal per period."""
    header = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
    norm = [_norm(c) for c in header]
    aez_i = norm.index("AGROECOLOGICAL ZONE")
    subloc_i = norm.index("SUBLOCATION")
    hh_i = norm.index("HH")
    class_i = norm.index("CLASS")
    animal_i = norm.index("ANIMAL_ID")
    age_i = next(i for i, v in enumerate(norm) if v.startswith("AGE (MONTHS)"))
    parity_i = next(i for i, v in enumerate(norm) if v.startswith("PARITY"))
    bcs0 = norm.index("BCS")
    block_start = bcs0 - 3  # block layout: DATE start, DATE end, DAYS, BCS, STATUS, LW_start, LW_end, LW_average, LW_flux

    records = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if _norm(row[animal_i]) == "ANIMAL_ID":
            continue  # stray repeated header row pasted mid-sheet
        animal_id = row[animal_i]
        if animal_id is None:
            continue
        base = dict(
            aez=row[aez_i], sublocation=row[subloc_i], hh=row[hh_i],
            class_raw=row[class_i], animal_id=str(animal_id).strip(),
            age_months=row[age_i], parity=row[parity_i],
        )
        for period in range(1, 5):
            b = block_start + 9 * (period - 1)
            if b + 8 >= len(row):
                continue
            rec = dict(base)
            rec.update(
                period=period,
                date_start=row[b + 0], date_end=row[b + 1], days=row[b + 2],
                bcs=row[b + 3], status_raw=row[b + 4],
                lw_start=row[b + 5], lw_end=row[b + 6],
                lw_average=row[b + 7], lw_flux_kg_day=row[b + 8],
            )
            records.append(rec)
    return records


def _parse_ef_sheet(ws):
    """Unpivot a category's DMI/MER sheet into one row per animal per period."""
    header_row_idx, header = None, None
    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=15, values_only=True), start=1):
        norm = [_norm(c) for c in row]
        if any(v.startswith("ANIMAL ID") for v in norm) and any("DMI" in v for v in norm):
            header_row_idx, header = i, norm
            break
    if header is None:
        raise ValueError("Could not locate header row in EF sheet")

    hh_i = header.index("HH")
    animal_i = next(i for i, v in enumerate(header) if v.startswith("ANIMAL ID"))
    dmi_idx = [i for i, v in enumerate(header) if "DMI" in v]

    records = []
    for row in ws.iter_rows(min_row=header_row_idx + 1, values_only=True):
        cell = _norm(row[animal_i])
        if cell in ("ANIMAL_ID", "ANIMAL ID"):
            continue  # stray repeated header row
        animal_id = row[animal_i]
        if animal_id is None:
            continue
        for period, dmi_i in enumerate(dmi_idx, start=1):
            records.append(dict(
                hh=row[hh_i],
                animal_id=str(animal_id).strip(),
                period=period,
                mean_lw_ef=row[dmi_i - 2],
                mer_total_mj_day=row[dmi_i - 1],
                dmi_kg_day=row[dmi_i],
                dmp_ch4_g_day=row[dmi_i + 1] if dmi_i + 1 < len(row) else None,
            ))
    return records


def load_raw_activity_long(path=RAW_XLSX):
    """Return the raw Kenya activity data reshaped to long format: one row per animal per period.

    Values are copied through as-is (no drops, no imputation, no renaming of
    categories, no numeric coercion of business fields). `_merge` reports
    whether a given (household, animal_id, period) had data in both the
    LW/BCS/status sheet and the DMI sheet, or only one of them.

    IMPORTANT CAVEAT (data-quality finding, kept visible on purpose): animal
    IDs in the source are not globally unique, and are not even reliably
    unique within (household, period) -- the same (hh, animal_id, period)
    combination sometimes maps to different BCS/live-weight readings on
    different rows of the same sheet. This looks like animal-slot reuse
    (an ID being recycled after an animal is sold/dies/is replaced) rather
    than random error, but it cannot be disambiguated from the columns
    available here. `lw_key_duplicated` / `ef_key_duplicated` flag every row
    that shares its (hh, animal_id, period) key with at least one other row
    in its own sheet, so clean.py can decide how to handle the ambiguity
    instead of it being silently resolved by this loader.
    """
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    frames = []
    for lw_sheet, ef_sheet, category_label in CATEGORY_SHEETS:
        lw_df = pd.DataFrame(_parse_lw_sheet(wb[lw_sheet]))
        ef_df = pd.DataFrame(_parse_ef_sheet(wb[ef_sheet]))

        key_cols = ["hh", "animal_id", "period"]
        lw_df["lw_key_duplicated"] = lw_df.duplicated(subset=key_cols, keep=False)
        ef_df["ef_key_duplicated"] = ef_df.duplicated(subset=key_cols, keep=False)

        merged = lw_df.merge(
            ef_df, on=key_cols, how="outer", indicator=True, suffixes=("", "_ef"),
        )
        merged["kenya_category"] = category_label
        merged["source_lw_sheet"] = lw_sheet
        merged["source_ef_sheet"] = ef_sheet
        frames.append(merged)

    long_df = pd.concat(frames, ignore_index=True)
    long_df["period_label"] = long_df["period"].map(PERIOD_LABELS)
    return long_df
