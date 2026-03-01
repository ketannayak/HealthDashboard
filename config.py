# ─────────────────────────────────────────────────────────────────────────────
# config.py — OKR targets and design constants
#
# To update your health targets, edit the TARGETS dictionary below.
# ─────────────────────────────────────────────────────────────────────────────

# ── Your Health OKR Targets ──────────────────────────────────────────────────
# Change these values to update your goals across the dashboard.

TARGETS = {
    "weight_lbs":               145.0,   # Target body weight in pounds
    "body_fat_pct":              18.0,   # Target body fat percentage
    "hrv_ms":                    40.0,   # Target HRV in milliseconds (higher = better)
    "sleep_hours":                7.5,   # Target sleep hours per night
    "recovery_pct":              67.0,   # Whoop green zone threshold (%)
    "resting_hr_bpm":            60.0,   # Target resting heart rate (lower = better)
    "weigh_days_per_week":        5.0,   # Days per week to step on the scale
    "sleep_goal_nights_per_week": 5.0,   # Nights per week hitting sleep target
    "green_days_per_month":      15.0,   # Green recovery days per month
    "deep_rem_pct":              40.0,   # Target combined deep + REM sleep %
}

OKR_YEAR = 2026

# ── Color Palette ─────────────────────────────────────────────────────────────

COLORS = {
    "background":     "#1a1a1a",
    "surface":        "#222222",
    "surface_2":      "#2a2a2a",
    "primary_text":   "#FFFFFF",
    "secondary_text": "#888888",
    "accent":         "#FF6B35",   # Orange
    "green":          "#22C55E",
    "yellow":         "#EAB308",
    "red":            "#EF4444",
    "border":         "#333333",
}
