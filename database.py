# ─────────────────────────────────────────────────────────────────────────────
# database.py — SQLite schema, data access, and sample data generation
# ─────────────────────────────────────────────────────────────────────────────

import sqlite3
import os
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "health.db")


def get_connection():
    return sqlite3.connect(DB_PATH)


def init_db():
    """Create all tables if they don't already exist."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS whoop_recovery (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            date          TEXT UNIQUE,
            recovery_score REAL,
            hrv_rmssd     REAL,
            resting_hr    REAL,
            spo2          REAL,
            created_at    TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS whoop_sleep (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            date               TEXT UNIQUE,
            sleep_start        TEXT,
            sleep_end          TEXT,
            total_sleep_hours  REAL,
            rem_hours          REAL,
            deep_hours         REAL,
            light_hours        REAL,
            sleep_performance  REAL,
            sleep_efficiency   REAL,
            created_at         TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS whoop_strain (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            date         TEXT UNIQUE,
            strain_score REAL,
            avg_hr       REAL,
            max_hr       REAL,
            kilojoules   REAL,
            created_at   TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS body_metrics (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            date            TEXT UNIQUE,
            weight_lbs      REAL,
            body_fat_pct    REAL,
            muscle_mass_lbs REAL,
            visceral_fat    REAL,
            body_water_pct  REAL,
            bmr             REAL,
            bmi             REAL,
            source          TEXT DEFAULT 'renpho',
            created_at      TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS meta (
            key   TEXT PRIMARY KEY,
            value TEXT
        );
    ''')

    conn.commit()
    conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# Sample data — realistic 60-day trajectory to show the dashboard working
# before real devices are connected. Automatically replaced by real data.
# ─────────────────────────────────────────────────────────────────────────────

def populate_sample_data():
    """Fill the database with 60 days of realistic sample data."""
    conn = get_connection()
    cursor = conn.cursor()

    # Only run if the DB is empty
    cursor.execute("SELECT COUNT(*) FROM whoop_recovery")
    if cursor.fetchone()[0] > 0:
        conn.close()
        return

    np.random.seed(42)

    today  = datetime(2026, 3, 1)
    start  = datetime(2026, 1, 1)
    days   = (today - start).days                            # 59 days
    dates  = [start + timedelta(days=i) for i in range(days)]
    dstrs  = [d.strftime('%Y-%m-%d') for d in dates]

    # ── Body metrics (Renpho) — ~5x/week, trending toward goals ──────────────
    w_trend  = np.linspace(164.5, 158.2, days)
    bf_trend = np.linspace(25.8, 23.1, days)
    mm_trend = np.linspace(118.0, 119.5, days)

    for i, (d, ds) in enumerate(zip(dates, dstrs)):
        if d.weekday() in (5, 6) and np.random.random() < 0.5:
            continue   # skip ~half of weekend days (realistic)

        weight  = round(w_trend[i]  + np.random.normal(0, 0.4), 1)
        bf      = round(bf_trend[i] + np.random.normal(0, 0.3), 1)
        muscle  = round(mm_trend[i] + np.random.normal(0, 0.2), 1)
        bmi     = round(weight / (1.75 ** 2) * 0.453592, 1)

        cursor.execute('''
            INSERT OR IGNORE INTO body_metrics
            (date, weight_lbs, body_fat_pct, muscle_mass_lbs,
             visceral_fat, body_water_pct, bmr, bmi, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'sample')
        ''', (ds, weight, bf, muscle,
              round(8.5  + np.random.normal(0, 0.5), 1),
              round(55.2 + np.random.normal(0, 0.8), 1),
              round(1780 + np.random.normal(0, 20),  0),
              bmi))

    # ── Recovery, HRV, resting HR (Whoop) ─────────────────────────────────────
    hrv_trend = np.linspace(30.5, 37.8, days)
    rhr_trend = np.linspace(65.2, 61.8, days)

    for i, ds in enumerate(dstrs):
        hrv      = max(15, round(hrv_trend[i] + np.random.normal(0, 4.0), 1))
        rhr      = round(rhr_trend[i] + np.random.normal(0, 2.0), 1)
        base_rec = (hrv - 20) / 35 * 70 + 30
        recovery = int(np.clip(base_rec + np.random.normal(0, 12), 1, 100))

        cursor.execute('''
            INSERT OR IGNORE INTO whoop_recovery
            (date, recovery_score, hrv_rmssd, resting_hr, spo2)
            VALUES (?, ?, ?, ?, ?)
        ''', (ds, recovery, hrv, rhr,
              round(97.5 + np.random.normal(0, 0.5), 1)))

    # ── Sleep (Whoop) ─────────────────────────────────────────────────────────
    sleep_trend = np.linspace(6.8, 7.4, days)

    for i, ds in enumerate(dstrs):
        total = max(4.5, min(10.0, round(sleep_trend[i] + np.random.normal(0, 0.6), 2)))
        rem   = round(total * np.random.uniform(0.18, 0.25), 2)
        deep  = round(total * np.random.uniform(0.12, 0.22), 2)
        light = max(0, round(total - rem - deep, 2))
        perf  = int(np.clip((total / 7.5) * 85 + np.random.normal(0, 8), 20, 100))

        cursor.execute('''
            INSERT OR IGNORE INTO whoop_sleep
            (date, total_sleep_hours, rem_hours, deep_hours,
             light_hours, sleep_performance, sleep_efficiency)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (ds, total, rem, deep, light, perf,
              round(np.random.uniform(82, 97), 1)))

    # ── Strain (Whoop) ────────────────────────────────────────────────────────
    for ds in dstrs:
        cursor.execute('''
            INSERT OR IGNORE INTO whoop_strain
            (date, strain_score, avg_hr, max_hr, kilojoules)
            VALUES (?, ?, ?, ?, ?)
        ''', (ds,
              round(np.random.uniform(5.0, 16.0), 1),
              round(np.random.uniform(62, 88),    0),
              round(np.random.uniform(140, 175),  0),
              round(np.random.uniform(6000, 12000), 0)))

    cursor.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES ('data_source', 'sample')"
    )
    conn.commit()
    conn.close()


def is_sample_data():
    """Returns True if the dashboard is still showing generated sample data."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM meta WHERE key = 'data_source'")
    row = cursor.fetchone()
    conn.close()
    return row is None or row[0] == 'sample'


# ─────────────────────────────────────────────────────────────────────────────
# Data access helpers
# ─────────────────────────────────────────────────────────────────────────────

def get_recovery_data(days=90):
    conn = get_connection()
    df = pd.read_sql_query(f'''
        SELECT date, recovery_score, hrv_rmssd, resting_hr, spo2
        FROM whoop_recovery
        WHERE date >= date('now', '-{days} days')
        ORDER BY date
    ''', conn, parse_dates=['date'])
    conn.close()
    return df


def get_sleep_data(days=90):
    conn = get_connection()
    df = pd.read_sql_query(f'''
        SELECT date, total_sleep_hours, rem_hours, deep_hours,
               light_hours, sleep_performance, sleep_efficiency
        FROM whoop_sleep
        WHERE date >= date('now', '-{days} days')
        ORDER BY date
    ''', conn, parse_dates=['date'])
    conn.close()
    return df


def get_body_metrics(days=365):
    conn = get_connection()
    df = pd.read_sql_query(f'''
        SELECT date, weight_lbs, body_fat_pct, muscle_mass_lbs,
               visceral_fat, body_water_pct, bmi
        FROM body_metrics
        WHERE date >= date('now', '-{days} days')
        ORDER BY date
    ''', conn, parse_dates=['date'])
    conn.close()
    return df


def get_strain_data(days=90):
    conn = get_connection()
    df = pd.read_sql_query(f'''
        SELECT date, strain_score, avg_hr, max_hr
        FROM whoop_strain
        WHERE date >= date('now', '-{days} days')
        ORDER BY date
    ''', conn, parse_dates=['date'])
    conn.close()
    return df


if __name__ == '__main__':
    print("Initializing database...")
    init_db()
    print("Loading sample data...")
    populate_sample_data()
    print("Done! Run 'python app.py' to start the dashboard.")
