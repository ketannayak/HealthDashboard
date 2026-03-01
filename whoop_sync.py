# ─────────────────────────────────────────────────────────────────────────────
# whoop_sync.py — Pull data from the Whoop API and store it in SQLite
#
# Run this whenever you want to refresh your data: python whoop_sync.py
# (daily is ideal; set up a cron job if you want it automatic)
# ─────────────────────────────────────────────────────────────────────────────

import os
import sqlite3
from datetime import datetime, timedelta

import requests
from dotenv import load_dotenv, set_key

from database import get_connection, init_db

ENV_PATH        = os.path.join(os.path.dirname(__file__), ".env")
WHOOP_TOKEN_URL = "https://api.prod.whoop.com/oauth/oauth2/token"
WHOOP_API_BASE  = "https://api.prod.whoop.com/developer/v1"

load_dotenv(ENV_PATH)


# ─────────────────────────────────────────────────────────────────────────────
# Auth helpers
# ─────────────────────────────────────────────────────────────────────────────

def _refresh_token():
    """Use the stored refresh token to get a new access token."""
    resp = requests.post(WHOOP_TOKEN_URL, data={
        'grant_type':    'refresh_token',
        'refresh_token': os.getenv('WHOOP_REFRESH_TOKEN'),
        'client_id':     os.getenv('WHOOP_CLIENT_ID'),
        'client_secret': os.getenv('WHOOP_CLIENT_SECRET'),
    })
    tokens = resp.json()
    if 'access_token' not in tokens:
        raise RuntimeError(f"Token refresh failed: {tokens}\n"
                           "Run 'python setup_whoop.py' to re-authorize.")
    set_key(ENV_PATH, 'WHOOP_ACCESS_TOKEN',  tokens['access_token'])
    set_key(ENV_PATH, 'WHOOP_REFRESH_TOKEN', tokens.get('refresh_token', os.getenv('WHOOP_REFRESH_TOKEN')))
    os.environ['WHOOP_ACCESS_TOKEN'] = tokens['access_token']
    return tokens['access_token']


def _get(endpoint, params=None):
    """GET from the Whoop API; auto-refreshes the token once on 401."""
    headers  = {'Authorization': f"Bearer {os.getenv('WHOOP_ACCESS_TOKEN')}"}
    response = requests.get(f"{WHOOP_API_BASE}{endpoint}", headers=headers, params=params)

    if response.status_code == 401:
        _refresh_token()
        headers  = {'Authorization': f"Bearer {os.getenv('WHOOP_ACCESS_TOKEN')}"}
        response = requests.get(f"{WHOOP_API_BASE}{endpoint}", headers=headers, params=params)

    response.raise_for_status()
    return response.json()


def _fetch_all(endpoint, params=None):
    """Fetch all pages from a paginated Whoop endpoint."""
    params  = dict(params or {})
    records = []
    while True:
        data    = _get(endpoint, params)
        records.extend(data.get('records', []))
        token   = data.get('next_token')
        if not token:
            break
        params['nextToken'] = token
    return records


# ─────────────────────────────────────────────────────────────────────────────
# Sync functions
# ─────────────────────────────────────────────────────────────────────────────

def _start_param(days):
    return (datetime.utcnow() - timedelta(days=days)).strftime('%Y-%m-%dT%H:%M:%SZ')


def sync_recovery(days=365):
    records = _fetch_all('/recovery', {'start': _start_param(days), 'limit': 25})
    conn    = get_connection()
    cur     = conn.cursor()
    saved   = 0

    for r in records:
        if r.get('score_state') != 'SCORED':
            continue
        s    = r.get('score', {})
        date = r['created_at'][:10]
        cur.execute('''
            INSERT OR REPLACE INTO whoop_recovery
            (date, recovery_score, hrv_rmssd, resting_hr, spo2)
            VALUES (?, ?, ?, ?, ?)
        ''', (date,
              s.get('recovery_score'),
              s.get('hrv_rmssd_milli'),
              s.get('resting_heart_rate'),
              s.get('spo2_percentage')))
        saved += 1

    conn.commit()
    conn.close()
    print(f"  ✓ Recovery:  {saved} records")


def sync_sleep(days=365):
    records = _fetch_all('/activity/sleep', {'start': _start_param(days), 'limit': 25})
    conn    = get_connection()
    cur     = conn.cursor()
    saved   = 0

    for r in records:
        if r.get('score_state') != 'SCORED' or r.get('nap'):
            continue
        s     = r.get('score', {})
        stage = s.get('stage_summary', {})
        ms    = 3_600_000   # ms → hours
        date  = r['end'][:10]   # use wake-up date

        total = (stage.get('total_in_bed_time_milli', 0)
                 - stage.get('total_awake_time_milli', 0)) / ms

        cur.execute('''
            INSERT OR REPLACE INTO whoop_sleep
            (date, sleep_start, sleep_end, total_sleep_hours,
             rem_hours, deep_hours, light_hours,
             sleep_performance, sleep_efficiency)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (date,
              r.get('start'), r.get('end'),
              round(total, 2),
              round(stage.get('total_rem_sleep_time_milli',       0) / ms, 2),
              round(stage.get('total_slow_wave_sleep_time_milli', 0) / ms, 2),
              round(stage.get('total_light_sleep_time_milli',     0) / ms, 2),
              s.get('sleep_performance_percentage'),
              s.get('sleep_efficiency_percentage')))
        saved += 1

    conn.commit()
    conn.close()
    print(f"  ✓ Sleep:     {saved} records")


def sync_strain(days=365):
    records = _fetch_all('/cycle', {'start': _start_param(days), 'limit': 25})
    conn    = get_connection()
    cur     = conn.cursor()
    saved   = 0

    for r in records:
        if r.get('score_state') != 'SCORED':
            continue
        s    = r.get('score', {})
        date = r['created_at'][:10]
        cur.execute('''
            INSERT OR REPLACE INTO whoop_strain
            (date, strain_score, avg_hr, max_hr, kilojoules)
            VALUES (?, ?, ?, ?, ?)
        ''', (date,
              s.get('strain'),
              s.get('average_heart_rate'),
              s.get('max_heart_rate'),
              s.get('kilojoule')))
        saved += 1

    conn.commit()
    conn.close()

    # Mark database as containing real Whoop data
    conn = get_connection()
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('data_source', 'real')")
    conn.commit()
    conn.close()

    print(f"  ✓ Strain:    {saved} records")


def sync_all(days=365):
    if not os.getenv('WHOOP_ACCESS_TOKEN'):
        print("No Whoop credentials found. Run 'python setup_whoop.py' first.")
        return

    print("Syncing Whoop data...")
    sync_recovery(days)
    sync_sleep(days)
    sync_strain(days)
    print("Sync complete!")


if __name__ == '__main__':
    init_db()
    sync_all()
