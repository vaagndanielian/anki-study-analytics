# Anki Honest Metrics Addon - Implementation Plan

## Overview

Create a native Anki addon (version 25.09.2 compatible) that brings the "Honest Metrics" analytics dashboard directly into Anki. The addon will provide real-time statistics using the proven formula: `Total = Learning + Review - Cheated`.

## Architecture Decision

**Approach: Hybrid Qt Dialog + WebView Dashboard**

After researching Anki's architecture, I recommend a hybrid approach:

1. **Qt Dialog container** - Stable, compatible with Anki 25.09.2
2. **WebView-based dashboard** - Renders interactive HTML/CSS charts (like the existing dashboard)
3. **Menu integration** - Accessible via Tools > Honest Metrics Dashboard
4. **Real-time data** - Queries Anki's revlog table directly (no CSV export needed)

This approach is more stable than hooking into the modern Svelte-based stats (which only one addon has successfully done) and provides full control over the UI.

## File Structure

```
honest_metrics/
├── __init__.py              # Main entry, menu setup, dialog launcher
├── manifest.json            # Addon metadata for AnkiWeb
├── config.json              # Default configuration
├── analyzer.py              # Core metrics calculation engine
├── ui/
│   ├── __init__.py
│   ├── main_window.py       # QDialog with WebView
│   └── charts.py            # Chart generation (matplotlib → base64 images)
└── web/
    ├── dashboard.html       # Main dashboard template
    └── dashboard.css        # Premium styling (zinc/indigo palette)
```

## Core Components

### 1. `analyzer.py` - Metrics Engine

Ported from existing `analyze.py` with these key functions:

```python
# Data extraction from Anki's revlog
def load_reviews_from_collection(col) -> dict

# Honest metrics transformation
def calculate_honest_metrics(daily_data, config) -> list

# Period analysis (baseline, months, custom)
def analyze_period(data, name) -> dict

# Best month finder
def find_best_month(data, config) -> dict
```

**Key Metrics Calculated:**
- `honest_total` = Learning + Review - Cheated
- `done_rate` = done_days / total_days × 100
- `median_done` = median of honest_total on done days
- `median_new_done` = median of learning on done days
- `longest_streak` = consecutive done days (Sunday-aware)
- `spirals_warning` = gaps >= 4 days
- `spirals_serious` = gaps >= 7 days
- `longest_gap` = maximum gap between done days

**Thresholds (configurable):**
- `FAST_THRESHOLD_MS = 1000` (cheating detection)
- `CHEAT_THRESHOLD_PCT = 80` (fake day threshold)
- `SPIRAL_WARNING_DAYS = 4`
- `SPIRAL_SERIOUS_DAYS = 7`
- `EXCLUDE_SUNDAYS = True`

### 2. `ui/main_window.py` - Dashboard Dialog

```python
class HonestMetricsDashboard(QDialog):
    """Main statistics window with WebView-based dashboard."""

    def __init__(self, mw):
        # Create QDialog with WebView
        # Set window size: 1200x800
        # Add refresh button

    def refresh_data(self):
        # Query revlog from mw.col.db
        # Calculate metrics
        # Generate HTML dashboard
        # Load into WebView
```

### 3. `ui/charts.py` - Chart Generators

Using matplotlib with Qt5Agg backend:

```python
def create_daily_chart(data, config) -> str  # Returns base64 PNG
def create_monthly_bars(periods) -> str
def create_heatmap(data) -> str  # GitHub-style activity calendar
def create_streak_chart(data) -> str
```

### 4. `web/dashboard.html` - Dashboard Template

Single-page HTML with embedded charts and KPI cards:

```html
<!DOCTYPE html>
<html>
<head>
    <style>/* Embedded from dashboard.css */</style>
</head>
<body>
    <!-- Header with title and refresh timestamp -->
    <header>
        <h1>Honest Metrics Dashboard</h1>
        <p>Last updated: {timestamp}</p>
    </header>

    <!-- KPI Cards Row -->
    <div class="kpi-row">
        <div class="kpi-card">
            <span class="kpi-label">Done Rate</span>
            <span class="kpi-value">{done_rate}%</span>
            <span class="kpi-delta">{delta_vs_baseline}</span>
        </div>
        <!-- More KPI cards... -->
    </div>

    <!-- Charts Section -->
    <section class="charts">
        <div class="chart-container">
            <h3>Daily Reviews (Last 90 Days)</h3>
            <img src="data:image/png;base64,{daily_chart}" />
        </div>
        <!-- More charts... -->
    </section>

    <!-- Detailed Metrics Table -->
    <section class="metrics-table">
        <table>
            <tr><th>Metric</th><th>Baseline</th><th>Best Month</th><th>Current</th></tr>
            <!-- Rows... -->
        </table>
    </section>
</body>
</html>
```

## Configuration (`config.json`)

```json
{
    "fast_threshold_ms": 1000,
    "cheat_threshold_pct": 80,
    "spiral_warning_days": 4,
    "spiral_serious_days": 7,
    "exclude_sundays": true,
    "benchmark_start": "2023-06-11",
    "benchmark_end": "2025-10-29",
    "show_heatmap": true,
    "days_to_display": 90
}
```

## Menu Integration

```python
# In __init__.py
from aqt import mw, gui_hooks
from aqt.qt import QAction
from aqt.utils import qconnect

def show_dashboard():
    from .ui.main_window import HonestMetricsDashboard
    dialog = HonestMetricsDashboard(mw)
    dialog.exec()

def setup_menu():
    action = QAction("Honest Metrics Dashboard", mw)
    qconnect(action.triggered, show_dashboard)
    mw.form.menuTools.addAction(action)

gui_hooks.main_window_did_init.append(setup_menu)
```

## UI Design

**Color Palette (matching existing reports):**
```css
:root {
    --primary: #18181B;      /* Zinc 950 */
    --secondary: #71717A;    /* Zinc 500 */
    --accent: #4F46E5;       /* Indigo 600 */
    --success: #10B981;      /* Emerald 500 */
    --danger: #EF4444;       /* Red 500 */
    --surface: #FFFFFF;
    --surface-alt: #FAFAFA;
}
```

**Layout:**
- Fixed 1200×800 window (resizable)
- 4-column KPI card row at top
- 2-column chart grid below
- Full-width metrics table at bottom
- Dark mode support (detect from Anki theme)

## Dashboard Sections

### 1. KPI Cards (4 cards)
- **Done Rate**: Current period vs baseline, with delta color
- **Median Volume**: Cards per done day
- **Longest Streak**: Consecutive days
- **Current Period**: Month name with status indicator

### 2. Charts (2×2 grid)
- **Daily Reviews (90 days)**: Line chart with 7-day MA
- **Monthly Comparison**: Bar chart (Baseline vs Best vs Current)
- **Activity Heatmap**: GitHub-style calendar (last 52 weeks)
- **Consistency Metrics**: Bar chart (streaks, spirals, gaps)

### 3. Detailed Table
Full metrics breakdown:
- Done Rate (%)
- Done / Total Days
- Median (done days)
- Median (calendar days)
- New Median (done)
- Longest Streak
- Spirals (>=4d / >=7d)
- Longest Gap
- Total Cards
- Best Day

## Implementation Steps

1. **Create addon folder structure** in the project
2. **Port analyzer.py** from existing analyze.py
3. **Build chart generators** using matplotlib
4. **Create dashboard HTML template** with CSS
5. **Build main_window.py** with WebView integration
6. **Add menu integration** in __init__.py
7. **Create manifest.json** and config.json
8. **Test with Anki 25.09.2**

## Qt6 Compatibility Notes

- Import from `aqt.qt` (not PyQt6 directly)
- Use `Qt.AlignmentFlag.AlignCenter` (qualified enums)
- Use `QWebEngineView` for WebView
- Use matplotlib `Qt5Agg` backend (works with Qt6)

## Estimated Addon Size

- Python code: ~30KB
- HTML/CSS: ~10KB
- Total (without matplotlib charts): ~50KB
- With embedded charts: ~200KB per refresh

## Future Enhancements (Not in v1.0)

1. Hook into native stats window (complex, low priority)
2. Export to PDF from within addon
3. Deck-specific filtering
4. Custom date range picker
5. AnkiWeb sync for cross-device stats
