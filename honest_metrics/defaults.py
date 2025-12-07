"""
Default configuration values for Honest Metrics addon.

Single source of truth for all default settings.
"""

DEFAULT_CONFIG = {
    # Cheating Detection
    'fast_threshold_ms': 1000,        # Reviews < this = cheated
    'cheat_threshold_pct': 80,        # Day with >= this % cheated = not honest

    # Gap Analysis (Spirals)
    'spiral_warning_days': 4,         # Gap >= this = warning
    'spiral_serious_days': 7,         # Gap >= this = serious

    # Day Exclusions
    'exclude_sundays': True,          # Sunday = planned rest day

    # Best Month Selection
    'best_month_min_done_rate': 85,   # Minimum % for "stable" month
    'min_days_for_month': 10,         # Minimum done days for valid month

    # Display Options
    'days_to_display': 90,            # Days in daily chart
    'weeks_in_heatmap': 52,           # Weeks in activity heatmap
}

# Dropdown options
DAYS_TO_DISPLAY_OPTIONS = [
    (30, "30 days"),
    (60, "60 days"),
    (90, "90 days"),
    (180, "6 months"),
    (365, "1 year"),
]

WEEKS_IN_HEATMAP_OPTIONS = [
    (13, "3 months"),
    (26, "6 months"),
    (52, "1 year"),
]
