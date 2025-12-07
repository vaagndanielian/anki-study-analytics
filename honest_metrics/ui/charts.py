"""
Chart generators for Honest Metrics addon.

Uses pure HTML/SVG for charts - no external dependencies.
Returns HTML strings for embedding in the dashboard.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional


# =============================================================================
# COLOR PALETTE - Premium Zinc & Indigo
# =============================================================================

COLORS = {
    'primary': '#18181B',
    'secondary': '#71717A',
    'tertiary': '#A1A1AA',
    'accent': '#4F46E5',
    'accent_light': '#E0E7FF',
    'success': '#10B981',
    'danger': '#EF4444',
    'warning': '#F59E0B',
    'surface': '#FFFFFF',
    'surface_alt': '#FAFAFA',
    'grid': '#E4E4E7',
    'learning': '#4F46E5',
    'review': '#10B981',
    'relearn': '#F59E0B',
    'cheated': '#EF4444',
    'total': '#18181B',
    'ma7': '#6366F1',
    'ma30': '#A5B4FC',
    'baseline': '#D4D4D8',
    'best': '#10B981',
    'current': '#4F46E5',
}


# =============================================================================
# SVG CHART HELPERS
# =============================================================================

def _moving_average(values: List[float], window: int) -> List[Optional[float]]:
    """Calculate moving average, returns None for positions without enough data."""
    result = []
    for i in range(len(values)):
        if i < window - 1:
            result.append(None)
        else:
            avg = sum(values[i - window + 1:i + 1]) / window
            result.append(avg)
    return result


def _scale_value(value: float, min_val: float, max_val: float, height: float) -> float:
    """Scale a value to SVG coordinates (inverted Y axis)."""
    if max_val == min_val:
        return height / 2
    return height - ((value - min_val) / (max_val - min_val) * height)


# =============================================================================
# DAILY REVIEWS CHART (SVG)
# =============================================================================

def create_daily_chart(daily_data: List[Dict], days: int = 90) -> str:
    """
    Create daily reviews bar chart with moving average line.
    Returns HTML/SVG string.
    """
    if len(daily_data) > days:
        data = daily_data[-days:]
    else:
        data = daily_data

    if not data:
        return "<p style='color: #71717A; text-align: center;'>No data available</p>"

    # Extract values
    dates = [d['date'] for d in data]
    totals = [max(0, d['honest_total']) for d in data]

    # Calculate moving averages
    ma7 = _moving_average(totals, 7)
    ma30 = _moving_average(totals, 30)

    # SVG dimensions
    width = 900
    height = 200
    padding_left = 50
    padding_right = 20
    padding_top = 20
    padding_bottom = 40
    chart_width = width - padding_left - padding_right
    chart_height = height - padding_top - padding_bottom

    # Scale
    max_val = max(totals) if totals else 100
    max_val = max(max_val, 10)  # Minimum scale

    # Bar width
    n_bars = len(totals)
    bar_width = max(2, (chart_width / n_bars) * 0.7)
    bar_gap = chart_width / n_bars

    # Build SVG
    svg_parts = [
        f'<svg viewBox="0 0 {width} {height}" style="width: 100%; height: auto;">',
        # Grid lines
        '<g class="grid">',
    ]

    # Y-axis grid lines and labels
    num_grid_lines = 5
    for i in range(num_grid_lines + 1):
        y = padding_top + (chart_height * i / num_grid_lines)
        val = max_val * (1 - i / num_grid_lines)
        svg_parts.append(
            f'<line x1="{padding_left}" y1="{y}" x2="{width - padding_right}" y2="{y}" '
            f'stroke="{COLORS["grid"]}" stroke-width="1" />'
        )
        svg_parts.append(
            f'<text x="{padding_left - 8}" y="{y + 4}" text-anchor="end" '
            f'font-size="10" fill="{COLORS["secondary"]}">{int(val)}</text>'
        )

    svg_parts.append('</g>')

    # Bars
    svg_parts.append('<g class="bars">')
    for i, val in enumerate(totals):
        x = padding_left + (i * bar_gap) + (bar_gap - bar_width) / 2
        bar_height = (val / max_val) * chart_height if max_val > 0 else 0
        y = padding_top + chart_height - bar_height

        svg_parts.append(
            f'<rect x="{x}" y="{y}" width="{bar_width}" height="{bar_height}" '
            f'fill="{COLORS["accent_light"]}" rx="1">'
            f'<title>{dates[i]}: {val} cards</title>'
            f'</rect>'
        )
    svg_parts.append('</g>')

    # MA7 line
    ma7_points = []
    for i, val in enumerate(ma7):
        if val is not None:
            x = padding_left + (i * bar_gap) + bar_gap / 2
            y = padding_top + _scale_value(val, 0, max_val, chart_height)
            ma7_points.append(f"{x},{y}")

    if ma7_points:
        svg_parts.append(
            f'<polyline points="{" ".join(ma7_points)}" '
            f'fill="none" stroke="{COLORS["ma7"]}" stroke-width="2" />'
        )

    # MA30 line
    ma30_points = []
    for i, val in enumerate(ma30):
        if val is not None:
            x = padding_left + (i * bar_gap) + bar_gap / 2
            y = padding_top + _scale_value(val, 0, max_val, chart_height)
            ma30_points.append(f"{x},{y}")

    if ma30_points:
        svg_parts.append(
            f'<polyline points="{" ".join(ma30_points)}" '
            f'fill="none" stroke="{COLORS["ma30"]}" stroke-width="2" stroke-dasharray="4,2" />'
        )

    # X-axis labels (show every ~2 weeks)
    label_interval = max(1, len(dates) // 6)
    svg_parts.append('<g class="x-labels">')
    for i in range(0, len(dates), label_interval):
        x = padding_left + (i * bar_gap) + bar_gap / 2
        y = height - 10
        try:
            date_obj = datetime.strptime(dates[i], "%Y-%m-%d")
            label = date_obj.strftime("%b %d")
        except:
            label = dates[i][-5:]
        svg_parts.append(
            f'<text x="{x}" y="{y}" text-anchor="middle" font-size="10" '
            f'fill="{COLORS["secondary"]}">{label}</text>'
        )
    svg_parts.append('</g>')

    # Legend
    svg_parts.append(f'''
        <g class="legend" transform="translate({width - 150}, {padding_top})">
            <line x1="0" y1="5" x2="20" y2="5" stroke="{COLORS["ma7"]}" stroke-width="2" />
            <text x="25" y="9" font-size="10" fill="{COLORS["secondary"]}">7-day MA</text>
            <line x1="0" y1="20" x2="20" y2="20" stroke="{COLORS["ma30"]}" stroke-width="2" stroke-dasharray="4,2" />
            <text x="25" y="24" font-size="10" fill="{COLORS["secondary"]}">30-day MA</text>
        </g>
    ''')

    svg_parts.append('</svg>')
    return '\n'.join(svg_parts)


# =============================================================================
# MONTHLY COMPARISON CHART (SVG)
# =============================================================================

def create_monthly_comparison(
    baseline: Dict,
    best_month: Dict,
    current_month: Optional[Dict] = None
) -> str:
    """Create grouped bar chart comparing periods."""

    # Prepare periods
    periods = []
    if baseline:
        periods.append({
            'label': 'Baseline',
            'color': COLORS['baseline'],
            'median_done': baseline['median_done'],
            'median_new': baseline.get('median_new_done', 0),
        })
    if best_month:
        try:
            label = datetime.strptime(best_month['month_name'][:7], "%Y-%m").strftime("%b %Y")
        except:
            label = 'Best'
        periods.append({
            'label': f'Best ({label})',
            'color': COLORS['best'],
            'median_done': best_month['median_done'],
            'median_new': best_month.get('median_new_done', 0),
        })
    if current_month:
        try:
            label = datetime.strptime(current_month['month_name'][:7], "%Y-%m").strftime("%b %Y")
        except:
            label = 'Current'
        periods.append({
            'label': label,
            'color': COLORS['current'],
            'median_done': current_month['median_done'],
            'median_new': current_month.get('median_new_done', 0),
        })

    if not periods:
        return "<p style='color: #71717A; text-align: center;'>No data available</p>"

    metrics = [
        {'key': 'median_done', 'label': 'Median Cards (Active Days)'},
        {'key': 'median_new', 'label': 'New Cards (Active Days)'},
    ]

    # SVG dimensions
    width = 500
    height = 250
    padding_left = 40
    padding_right = 20
    padding_top = 30
    padding_bottom = 60

    chart_width = width - padding_left - padding_right
    chart_height = height - padding_top - padding_bottom

    n_groups = len(metrics)
    n_bars = len(periods)
    group_width = chart_width / n_groups
    bar_width = (group_width * 0.7) / n_bars

    # Max value
    max_val = max(
        max([p['median_done'] for p in periods]),
        max([p['median_new'] for p in periods])
    )
    max_val = max(max_val, 10)

    svg_parts = [f'<svg viewBox="0 0 {width} {height}" style="width: 100%; height: auto;">']

    # Grid lines
    for i in range(5):
        y = padding_top + (chart_height * i / 4)
        val = max_val * (1 - i / 4)
        svg_parts.append(
            f'<line x1="{padding_left}" y1="{y}" x2="{width - padding_right}" y2="{y}" '
            f'stroke="{COLORS["grid"]}" stroke-width="1" />'
        )
        svg_parts.append(
            f'<text x="{padding_left - 5}" y="{y + 4}" text-anchor="end" '
            f'font-size="9" fill="{COLORS["secondary"]}">{int(val)}</text>'
        )

    # Bars
    for g_idx, metric in enumerate(metrics):
        group_x = padding_left + g_idx * group_width + group_width * 0.15

        for p_idx, period in enumerate(periods):
            val = period[metric['key']]
            x = group_x + p_idx * bar_width
            bar_height = (val / max_val) * chart_height if max_val > 0 else 0
            y = padding_top + chart_height - bar_height

            svg_parts.append(
                f'<rect x="{x}" y="{y}" width="{bar_width - 2}" height="{bar_height}" '
                f'fill="{period["color"]}" rx="2">'
                f'<title>{period["label"]}: {val:.0f}</title>'
                f'</rect>'
            )

            # Value label
            if val > 0:
                svg_parts.append(
                    f'<text x="{x + bar_width/2 - 1}" y="{y - 5}" text-anchor="middle" '
                    f'font-size="10" font-weight="bold" fill="{COLORS["primary"]}">{int(val)}</text>'
                )

        # Group label
        label_x = padding_left + g_idx * group_width + group_width / 2
        svg_parts.append(
            f'<text x="{label_x}" y="{height - 35}" text-anchor="middle" '
            f'font-size="10" fill="{COLORS["primary"]}">{metric["label"]}</text>'
        )

    # Legend
    legend_y = height - 15
    legend_x = padding_left
    for i, period in enumerate(periods):
        x = legend_x + i * 120
        svg_parts.append(
            f'<rect x="{x}" y="{legend_y - 8}" width="12" height="12" fill="{period["color"]}" rx="2" />'
        )
        svg_parts.append(
            f'<text x="{x + 16}" y="{legend_y + 2}" font-size="10" fill="{COLORS["secondary"]}">'
            f'{period["label"]}</text>'
        )

    svg_parts.append('</svg>')
    return '\n'.join(svg_parts)


# =============================================================================
# CONSISTENCY METRICS CHART (SVG)
# =============================================================================

def create_consistency_chart(
    baseline: Dict,
    best_month: Dict,
    current_month: Optional[Dict] = None
) -> str:
    """Create consistency metrics comparison chart."""

    periods = []
    if baseline:
        periods.append({
            'label': 'Baseline',
            'color': COLORS['baseline'],
            'longest_streak': baseline['longest_streak'],
            'spirals': baseline['spirals_warning'],
            'max_gap': baseline['longest_gap']['days'],
        })
    if best_month:
        try:
            label = datetime.strptime(best_month['month_name'][:7], "%Y-%m").strftime("%b %Y")
        except:
            label = 'Best'
        periods.append({
            'label': f'Best ({label})',
            'color': COLORS['best'],
            'longest_streak': best_month['longest_streak'],
            'spirals': best_month['spirals_warning'],
            'max_gap': best_month['longest_gap']['days'],
        })
    if current_month:
        try:
            label = datetime.strptime(current_month['month_name'][:7], "%Y-%m").strftime("%b %Y")
        except:
            label = 'Current'
        periods.append({
            'label': label,
            'color': COLORS['current'],
            'longest_streak': current_month['longest_streak'],
            'spirals': current_month['spirals_warning'],
            'max_gap': current_month['longest_gap']['days'],
        })

    if not periods:
        return "<p style='color: #71717A; text-align: center;'>No data available</p>"

    metrics = [
        {'key': 'longest_streak', 'label': 'Longest Streak'},
        {'key': 'spirals', 'label': 'Spirals (>=4d)'},
        {'key': 'max_gap', 'label': 'Max Gap (days)'},
    ]

    # SVG dimensions
    width = 500
    height = 250
    padding_left = 40
    padding_right = 20
    padding_top = 30
    padding_bottom = 60

    chart_width = width - padding_left - padding_right
    chart_height = height - padding_top - padding_bottom

    n_groups = len(metrics)
    n_bars = len(periods)
    group_width = chart_width / n_groups
    bar_width = (group_width * 0.7) / n_bars

    # Max value
    all_vals = []
    for p in periods:
        all_vals.extend([p['longest_streak'], p['spirals'], p['max_gap']])
    max_val = max(all_vals) if all_vals else 10
    max_val = max(max_val, 5)

    svg_parts = [f'<svg viewBox="0 0 {width} {height}" style="width: 100%; height: auto;">']

    # Grid lines
    for i in range(5):
        y = padding_top + (chart_height * i / 4)
        val = max_val * (1 - i / 4)
        svg_parts.append(
            f'<line x1="{padding_left}" y1="{y}" x2="{width - padding_right}" y2="{y}" '
            f'stroke="{COLORS["grid"]}" stroke-width="1" />'
        )
        svg_parts.append(
            f'<text x="{padding_left - 5}" y="{y + 4}" text-anchor="end" '
            f'font-size="9" fill="{COLORS["secondary"]}">{int(val)}</text>'
        )

    # Bars
    for g_idx, metric in enumerate(metrics):
        group_x = padding_left + g_idx * group_width + group_width * 0.15

        for p_idx, period in enumerate(periods):
            val = period[metric['key']]
            x = group_x + p_idx * bar_width
            bar_height = (val / max_val) * chart_height if max_val > 0 else 0
            y = padding_top + chart_height - bar_height

            svg_parts.append(
                f'<rect x="{x}" y="{y}" width="{bar_width - 2}" height="{bar_height}" '
                f'fill="{period["color"]}" rx="2">'
                f'<title>{period["label"]}: {val}</title>'
                f'</rect>'
            )

            # Value label
            if val > 0:
                svg_parts.append(
                    f'<text x="{x + bar_width/2 - 1}" y="{y - 5}" text-anchor="middle" '
                    f'font-size="10" font-weight="bold" fill="{COLORS["primary"]}">{int(val)}</text>'
                )

        # Group label
        label_x = padding_left + g_idx * group_width + group_width / 2
        svg_parts.append(
            f'<text x="{label_x}" y="{height - 35}" text-anchor="middle" '
            f'font-size="10" fill="{COLORS["primary"]}">{metric["label"]}</text>'
        )

    # Legend
    legend_y = height - 15
    legend_x = padding_left
    for i, period in enumerate(periods):
        x = legend_x + i * 120
        svg_parts.append(
            f'<rect x="{x}" y="{legend_y - 8}" width="12" height="12" fill="{period["color"]}" rx="2" />'
        )
        svg_parts.append(
            f'<text x="{x + 16}" y="{legend_y + 2}" font-size="10" fill="{COLORS["secondary"]}">'
            f'{period["label"]}</text>'
        )

    svg_parts.append('</svg>')
    return '\n'.join(svg_parts)


# =============================================================================
# ACTIVITY HEATMAP (SVG - GitHub style)
# =============================================================================

def create_heatmap(daily_data: List[Dict], weeks: int = 52) -> str:
    """Create GitHub-style activity heatmap."""

    if not daily_data:
        return "<p style='color: #71717A; text-align: center;'>No data available</p>"

    # Create date -> value mapping
    date_values = {d['date']: d['honest_total'] for d in daily_data}

    # Calculate date range
    today = datetime.now().date()
    # Start from Sunday of current week, go back N weeks
    days_since_sunday = (today.weekday() + 1) % 7
    end_date = today
    start_date = today - timedelta(days=weeks * 7 + days_since_sunday)

    # Cell dimensions
    cell_size = 12
    cell_gap = 2
    padding_left = 30
    padding_top = 20
    padding_bottom = 20

    # Calculate dimensions
    width = padding_left + (weeks + 1) * (cell_size + cell_gap) + 20
    height = padding_top + 7 * (cell_size + cell_gap) + padding_bottom

    # Color scale
    max_val = max(date_values.values()) if date_values else 100
    max_val = max(max_val, 10)

    def get_color(val):
        if val == 0:
            return '#EBEDF0'
        ratio = min(val / max_val, 1.0)
        if ratio < 0.25:
            return '#E0E7FF'
        elif ratio < 0.5:
            return '#A5B4FC'
        elif ratio < 0.75:
            return '#6366F1'
        else:
            return '#4F46E5'

    svg_parts = [f'<svg viewBox="0 0 {width} {height}" style="width: 100%; height: auto;">']

    # Day labels
    day_labels = ['Mon', '', 'Wed', '', 'Fri', '', '']
    for i, label in enumerate(day_labels):
        if label:
            y = padding_top + i * (cell_size + cell_gap) + cell_size - 2
            svg_parts.append(
                f'<text x="0" y="{y}" font-size="9" fill="{COLORS["secondary"]}">{label}</text>'
            )

    # Generate cells
    current = start_date
    week_idx = 0
    month_labels = []
    last_month = None

    while current <= end_date:
        # Track month changes for labels
        if current.month != last_month:
            last_month = current.month
            month_labels.append((week_idx, current.strftime('%b')))

        day_of_week = (current.weekday() + 1) % 7  # Sunday = 0

        x = padding_left + week_idx * (cell_size + cell_gap)
        y = padding_top + day_of_week * (cell_size + cell_gap)

        date_str = current.strftime("%Y-%m-%d")
        val = date_values.get(date_str, 0)
        color = get_color(val)

        svg_parts.append(
            f'<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}" '
            f'fill="{color}" rx="2">'
            f'<title>{date_str}: {val} cards</title>'
            f'</rect>'
        )

        if day_of_week == 6:
            week_idx += 1

        current += timedelta(days=1)

    # Month labels
    for week, label in month_labels:
        if week < weeks:
            x = padding_left + week * (cell_size + cell_gap)
            svg_parts.append(
                f'<text x="{x}" y="12" font-size="9" fill="{COLORS["secondary"]}">{label}</text>'
            )

    # Legend
    legend_x = width - 120
    legend_y = height - 12
    svg_parts.append(f'<text x="{legend_x - 25}" y="{legend_y + 4}" font-size="9" fill="{COLORS["secondary"]}">Less</text>')
    colors = ['#EBEDF0', '#E0E7FF', '#A5B4FC', '#6366F1', '#4F46E5']
    for i, color in enumerate(colors):
        svg_parts.append(
            f'<rect x="{legend_x + i * 14}" y="{legend_y - 4}" width="12" height="12" fill="{color}" rx="2" />'
        )
    svg_parts.append(f'<text x="{legend_x + 75}" y="{legend_y + 4}" font-size="9" fill="{COLORS["secondary"]}">More</text>')

    svg_parts.append('</svg>')
    return '\n'.join(svg_parts)


# =============================================================================
# MONTHLY TREND CHART (SVG)
# =============================================================================

def create_monthly_trend(all_months: List[Dict]) -> str:
    """Create monthly trend line chart."""

    if not all_months or len(all_months) < 2:
        return ""

    # Sort by date
    months = sorted(all_months, key=lambda x: x['month_name'])[-12:]  # Last 12 months

    if len(months) < 2:
        return ""

    # Extract data
    labels = []
    done_rates = []
    median_dones = []

    for m in months:
        try:
            label = datetime.strptime(m['month_name'][:7], "%Y-%m").strftime("%b '%y")
        except:
            label = m['month_name'][:7]
        labels.append(label)
        done_rates.append(m['done_rate'])
        median_dones.append(m['median_done'])

    # SVG dimensions
    width = 900
    height = 200
    padding_left = 50
    padding_right = 50
    padding_top = 30
    padding_bottom = 40

    chart_width = width - padding_left - padding_right
    chart_height = height - padding_top - padding_bottom

    n_points = len(months)
    x_step = chart_width / (n_points - 1) if n_points > 1 else chart_width

    # Scales
    max_rate = 100
    max_median = max(median_dones) if median_dones else 100
    max_median = max(max_median, 10)

    svg_parts = [f'<svg viewBox="0 0 {width} {height}" style="width: 100%; height: auto;">']

    # Grid lines (for done rate scale 0-100)
    for i in range(5):
        y = padding_top + (chart_height * i / 4)
        val = 100 - (i * 25)
        svg_parts.append(
            f'<line x1="{padding_left}" y1="{y}" x2="{width - padding_right}" y2="{y}" '
            f'stroke="{COLORS["grid"]}" stroke-width="1" />'
        )
        svg_parts.append(
            f'<text x="{padding_left - 8}" y="{y + 4}" text-anchor="end" '
            f'font-size="9" fill="{COLORS["success"]}">{int(val)}%</text>'
        )

    # Done rate line
    rate_points = []
    for i, rate in enumerate(done_rates):
        x = padding_left + i * x_step
        y = padding_top + ((100 - rate) / 100) * chart_height
        rate_points.append(f"{x},{y}")

    svg_parts.append(
        f'<polyline points="{" ".join(rate_points)}" '
        f'fill="none" stroke="{COLORS["success"]}" stroke-width="2" />'
    )

    # Done rate dots
    for i, rate in enumerate(done_rates):
        x = padding_left + i * x_step
        y = padding_top + ((100 - rate) / 100) * chart_height
        svg_parts.append(
            f'<circle cx="{x}" cy="{y}" r="4" fill="{COLORS["success"]}">'
            f'<title>{labels[i]}: {rate:.1f}%</title></circle>'
        )

    # Median line (secondary Y axis)
    median_points = []
    for i, med in enumerate(median_dones):
        x = padding_left + i * x_step
        y = padding_top + ((max_median - med) / max_median) * chart_height
        median_points.append(f"{x},{y}")

    svg_parts.append(
        f'<polyline points="{" ".join(median_points)}" '
        f'fill="none" stroke="{COLORS["accent"]}" stroke-width="2" stroke-dasharray="5,3" />'
    )

    # Median dots
    for i, med in enumerate(median_dones):
        x = padding_left + i * x_step
        y = padding_top + ((max_median - med) / max_median) * chart_height
        svg_parts.append(
            f'<rect x="{x-3}" y="{y-3}" width="6" height="6" fill="{COLORS["accent"]}">'
            f'<title>{labels[i]}: {med:.0f} cards</title></rect>'
        )

    # Right Y axis labels (for median)
    for i in range(5):
        y = padding_top + (chart_height * i / 4)
        val = max_median * (1 - i / 4)
        svg_parts.append(
            f'<text x="{width - padding_right + 8}" y="{y + 4}" text-anchor="start" '
            f'font-size="9" fill="{COLORS["accent"]}">{int(val)}</text>'
        )

    # X axis labels
    for i, label in enumerate(labels):
        x = padding_left + i * x_step
        svg_parts.append(
            f'<text x="{x}" y="{height - 15}" text-anchor="middle" '
            f'font-size="9" fill="{COLORS["secondary"]}" transform="rotate(-30 {x} {height - 15})">{label}</text>'
        )

    # Legend
    svg_parts.append(f'''
        <g transform="translate({padding_left}, 10)">
            <line x1="0" y1="0" x2="20" y2="0" stroke="{COLORS["success"]}" stroke-width="2" />
            <text x="25" y="4" font-size="10" fill="{COLORS["secondary"]}">Done Rate %</text>
            <line x1="100" y1="0" x2="120" y2="0" stroke="{COLORS["accent"]}" stroke-width="2" stroke-dasharray="5,3" />
            <text x="125" y="4" font-size="10" fill="{COLORS["secondary"]}">Median Cards</text>
        </g>
    ''')

    svg_parts.append('</svg>')
    return '\n'.join(svg_parts)
