# Health Dashboard

A personal health tracking dashboard built with [Plotly Dash](https://dash.plotly.com/). Pulls data from **Whoop 5.0** (sleep, recovery, HRV, strain) and a **Renpho smart scale** (weight, body fat %, muscle mass) to give a unified view of health progress over time.

---

## Features

- **Summary cards** — today's recovery score, current weight, last night's sleep, and HRV vs. target
- **6 trend charts** — weight, body fat %, HRV, resting heart rate, sleep duration, recovery + strain
- **OKR progress tracking** — 4 health objectives with key results and on-track / at-risk / needs-work status
- **Insights panel** — rule-based observations (e.g. HRV trending up, sleep goal streak)
- **Dark theme** — clean, polished UI with orange accents
- **Date range filter** — view last 30, 60, 90 days, or YTD
- **Sample data** — ships with 60 days of realistic sample data so the dashboard looks great out of the box

---

## Tech Stack

| Layer | Tool |
|---|---|
| Dashboard framework | [Plotly Dash](https://dash.plotly.com/) |
| Charts | [Plotly](https://plotly.com/python/) |
| Layout | [Dash Bootstrap Components](https://dash-bootstrap-components.opensource.faculty.ai/) |
| Data processing | [Pandas](https://pandas.pydata.org/) |
| Storage | SQLite (local file) |
| Whoop integration | [Whoop Developer API v1](https://developer.whoop.com) (OAuth 2.0) |
| Renpho integration | CSV export from Renpho app |

---

## Project Structure

```
health-dashboard/
├── app.py               # Main Dash application — run this
├── config.py            # OKR targets and color constants (edit to change goals)
├── database.py          # SQLite schema, sample data, and data access helpers
├── whoop_sync.py        # Pulls data from the Whoop API
├── ingest_renpho.py     # Reads Renpho CSV exports
├── setup_whoop.py       # One-time Whoop OAuth setup wizard
├── requirements.txt     # Python dependencies
├── .env.example         # Credential template (copy to .env and fill in)
├── assets/
│   └── style.css        # Dark theme CSS
└── data/
    └── renpho/          # Drop Renpho CSV exports here
```

---

## Setup

### 1. Clone and install dependencies

```bash
git clone https://github.com/ketannayak/HealthDashboard.git
cd HealthDashboard

python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run with sample data

```bash
python app.py
```

Open **http://localhost:8050** — the dashboard loads immediately with 60 days of realistic sample data so you can see how everything looks before connecting real devices.

---

## Connecting Real Data

### Whoop

1. Go to [developer.whoop.com](https://developer.whoop.com) and create a developer app
2. Set the redirect URI to `http://localhost:8080/callback`
3. Copy `.env.example` to `.env` and fill in your Client ID and Client Secret
4. Run the one-time setup wizard:
   ```bash
   python setup_whoop.py
   ```
   This opens your browser to authorize access and saves tokens to `.env` automatically.
5. Sync your data:
   ```bash
   python whoop_sync.py
   ```
   Run this daily (or set up a cron job) to keep your data fresh.

### Renpho Scale

1. Open the **Renpho app** on your phone
2. Go to **Trends → History Data → Export Data**
3. Select your date range, export, and email the CSV to yourself
4. Drop the CSV file into the `data/renpho/` folder
5. Run:
   ```bash
   python ingest_renpho.py
   ```
   Repeat whenever you want to import new measurements.

---

## Updating Your Health Targets

Open `config.py` and edit the `TARGETS` dictionary — this is the only file you need to touch to change any goal:

```python
TARGETS = {
    "weight_lbs":               145.0,   # Target body weight in pounds
    "body_fat_pct":              18.0,   # Target body fat percentage
    "hrv_ms":                    40.0,   # Target HRV in milliseconds
    "sleep_hours":                7.5,   # Target sleep hours per night
    "recovery_pct":              67.0,   # Whoop green zone threshold
    "resting_hr_bpm":            60.0,   # Target resting heart rate
    ...
}
```

Changes take effect on the next dashboard refresh — no other files need editing.

---

## Health OKRs

The dashboard tracks four annual objectives:

| Objective | Key Results |
|---|---|
| Sleep Like an Athlete | Avg sleep ≥ 7.5 hrs, recovery ≥ 67%, HRV ≥ 40ms, REM+Deep ≥ 40% |
| Improve Body Composition | Reach target weight, reach target body fat % |
| Build Cardiovascular Base | Resting HR < 60 bpm, HRV ≥ 40ms (30-day avg) |
| Build Consistent Habits | Weigh in ≥ 5x/week, sleep goal ≥ 5 nights/week, green recovery ≥ 15 days/month |

---

## Data Privacy

- `.env` (Whoop credentials) and `health.db` (your health data) are excluded from version control via `.gitignore`
- All data is stored locally — nothing is sent anywhere beyond the Whoop and Renpho APIs you already use
- `data/renpho/*.csv` exports are also gitignored
