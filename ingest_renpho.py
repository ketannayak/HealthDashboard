# ─────────────────────────────────────────────────────────────────────────────
# ingest_renpho.py — Import Renpho CSV exports into SQLite
#
# How to use:
#   1. Open the Renpho app → Trends → History Data → Export Data
#   2. Email the CSV to yourself and save it to:  data/renpho/
#   3. Run: python ingest_renpho.py
# ─────────────────────────────────────────────────────────────────────────────

import os
import glob

import pandas as pd

from database import get_connection, init_db

RENPHO_DIR = os.path.join(os.path.dirname(__file__), "data", "renpho")

# Map of Renpho column names → internal names
# Handles slight variations between Renpho app versions
_COL_MAP = {
    'Time of Measurement':   'date',
    'Weight':                'weight_raw',
    'BMI':                   'bmi',
    'Body Fat (%)':          'body_fat_pct',
    'Body Fat':              'body_fat_pct',
    'Fat-free Body Weight':  'fat_free_raw',
    'Muscle Mass':           'muscle_mass_raw',
    'Visceral Fat':          'visceral_fat',
    'Body Water (%)':        'body_water_pct',
    'Body Water':            'body_water_pct',
    'Skeletal Muscle (%)':   'skeletal_muscle_pct',
    'BMR (kcal)':            'bmr',
    'BMR':                   'bmr',
    'Metabolic Age':         'metabolic_age',
    'Bone Mass':             'bone_mass_raw',
    'Protein (%)':           'protein_pct',
    'Protein':               'protein_pct',
}


def _to_lbs(value):
    """Convert a weight value (string or float) to pounds."""
    if pd.isna(value):
        return None
    s = str(value).strip().lower()
    try:
        if 'kg' in s:
            return round(float(s.replace('kg', '').strip()) * 2.20462, 1)
        elif 'lb' in s:
            return round(float(s.replace('lbs', '').replace('lb', '').strip()), 1)
        else:
            v = float(s)
            # Heuristic: if value < 50 it's probably kg
            return round(v * 2.20462, 1) if v < 50 else round(v, 1)
    except ValueError:
        return None


def ingest_file(filepath):
    """Parse one Renpho CSV and insert rows into body_metrics."""
    try:
        df = pd.read_csv(filepath)
    except Exception as e:
        print(f"  ✗ Could not read {os.path.basename(filepath)}: {e}")
        return 0

    df.columns = [c.strip() for c in df.columns]
    df = df.rename(columns={k: v for k, v in _COL_MAP.items() if k in df.columns})

    if 'date' not in df.columns:
        print(f"  ✗ No date column found in {os.path.basename(filepath)}")
        return 0

    df['date'] = pd.to_datetime(df['date'], errors='coerce').dt.strftime('%Y-%m-%d')
    df = df.dropna(subset=['date'])

    if 'weight_raw' in df.columns:
        df['weight_lbs'] = df['weight_raw'].apply(_to_lbs)
    if 'muscle_mass_raw' in df.columns:
        df['muscle_mass_lbs'] = df['muscle_mass_raw'].apply(_to_lbs)

    conn  = get_connection()
    cur   = conn.cursor()
    saved = 0

    for _, row in df.iterrows():
        try:
            cur.execute('''
                INSERT OR REPLACE INTO body_metrics
                (date, weight_lbs, body_fat_pct, muscle_mass_lbs,
                 visceral_fat, body_water_pct, bmr, bmi, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'renpho')
            ''', (
                row.get('date'),
                row.get('weight_lbs'),
                row.get('body_fat_pct'),
                row.get('muscle_mass_lbs'),
                row.get('visceral_fat'),
                row.get('body_water_pct'),
                row.get('bmr'),
                row.get('bmi'),
            ))
            saved += 1
        except Exception:
            pass

    # Mark database as containing real body data
    cur.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('data_source', 'real')")
    conn.commit()
    conn.close()
    return saved


def ingest_all():
    """Process all CSVs found in data/renpho/."""
    os.makedirs(RENPHO_DIR, exist_ok=True)
    files = glob.glob(os.path.join(RENPHO_DIR, "*.csv"))

    if not files:
        print(f"No CSV files found in data/renpho/")
        print("Export from the Renpho app and drop the file there, then re-run.")
        return

    print(f"Found {len(files)} file(s) — importing...")
    total = 0
    for f in files:
        print(f"  Processing {os.path.basename(f)}...")
        n = ingest_file(f)
        print(f"  ✓ {n} records imported")
        total += n

    print(f"\nDone! {total} total body metric records in the database.")


if __name__ == '__main__':
    init_db()
    ingest_all()
