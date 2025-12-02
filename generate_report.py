#!/usr/bin/env python3
"""
Anki Benchmark PDF Report Generator

Generates a single-page landscape PDF report containing:
- Benchmark: Baseline vs Best Month (fixed benchmark period)
- Monthly comparisons: months after benchmark period (auto-detected)

Professional dashboard layout with color charts.

Usage:
    python generate_report.py                    # Generate report
    python generate_report.py -o custom.pdf      # Custom output filename
"""

import io
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

from analyze import (
    BENCHMARK_START, BENCHMARK_END,
    load_from_db, calculate_honest_metrics,
    analyze_anki, find_best_month, analyze_month,
)

PROJECT_ROOT = Path(__file__).parent
REPORTS_DIR = PROJECT_ROOT / "reports"

# =============================================================================
# COLOR SCHEME
# =============================================================================

COLORS = {
    'baseline': '#78909C',      # Blue Grey - neutral baseline
    'best_month': '#43A047',    # Green - achievement/target
    'current': '#1E88E5',       # Blue - current focus
    'positive': '#2E7D32',      # Dark Green - positive delta
    'negative': '#C62828',      # Red - negative delta
    'neutral': '#616161',       # Grey - neutral
}

# ReportLab colors
RL_COLORS = {
    'baseline': colors.HexColor('#78909C'),
    'best_month': colors.HexColor('#43A047'),
    'current': colors.HexColor('#1E88E5'),
    'positive': colors.HexColor('#2E7D32'),
    'negative': colors.HexColor('#C62828'),
    'header_bg': colors.HexColor('#ECEFF1'),
    'light_grey': colors.HexColor('#F5F5F5'),
    'border': colors.HexColor('#B0BEC5'),
}

# =============================================================================
# CONFIGURATION
# =============================================================================

# Minimum days for a month to be included in report
MIN_DAYS_FOR_MONTH = 7

# First post-benchmark month (skip partial October)
FIRST_POST_BENCHMARK_MONTH = "2025-11"


# =============================================================================
# CHART GENERATOR
# =============================================================================

def create_comparison_chart(periods: list) -> io.BytesIO:
    """
    Create professional color bar chart comparing all periods.

    Args:
        periods: list of dicts with 'name', 'done_rate', 'median_done', 'median_new_done', 'color'

    Returns:
        BytesIO buffer with PNG image
    """
    metrics = ['Done Rate (%)', 'Median Cards\n(per done day)', 'Median New\n(per done day)']

    n_periods = len(periods)
    n_metrics = len(metrics)

    # Extract values
    values = []
    for p in periods:
        values.append([p['done_rate'], p['median_done'], p['median_new_done']])

    # Create figure - wider for landscape
    fig, ax = plt.subplots(figsize=(10, 3.5), dpi=150)

    x = np.arange(n_metrics)
    total_width = 0.7
    bar_width = total_width / n_periods

    # Draw bars for each period
    for i, (period, vals) in enumerate(zip(periods, values)):
        offset = (i - n_periods/2 + 0.5) * bar_width
        bars = ax.bar(x + offset, vals, bar_width,
                     label=period['label'],
                     color=period['color'],
                     edgecolor='white',
                     linewidth=0.5)

        # Value labels on bars
        for bar, val in zip(bars, vals):
            height = bar.get_height()
            label = f'{int(val)}' if val == int(val) else f'{val:.1f}'
            ax.annotate(label,
                       xy=(bar.get_x() + bar.get_width()/2, height),
                       xytext=(0, 3),
                       textcoords="offset points",
                       ha='center', va='bottom',
                       fontsize=9, fontweight='bold',
                       color='#333333')

    # Styling
    ax.set_xticks(x)
    ax.set_xticklabels(metrics, fontsize=11, fontweight='medium')
    ax.set_ylabel('Value', fontsize=10)

    # Legend - horizontal at top
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, 1.15),
              ncol=n_periods, fontsize=10, frameon=False)

    # Clean look
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#CCCCCC')
    ax.spines['bottom'].set_color('#CCCCCC')
    ax.tick_params(axis='both', colors='#666666', labelsize=9)
    ax.yaxis.grid(True, linestyle='--', alpha=0.3)
    ax.set_axisbelow(True)

    plt.tight_layout()

    # Save to buffer
    buffer = io.BytesIO()
    plt.savefig(buffer, format='png', bbox_inches='tight',
                facecolor='white', edgecolor='none', dpi=150)
    plt.close(fig)
    buffer.seek(0)

    return buffer


# =============================================================================
# DELTA FORMATTING
# =============================================================================

def fmt_delta(val, suffix=''):
    """Format delta with +/- sign and color indicator."""
    if val == 0:
        return "0", 'neutral'
    sign = "+" if val > 0 else ""
    if isinstance(val, float):
        text = f"{sign}{val:.1f}{suffix}"
    else:
        text = f"{sign}{val}{suffix}"
    color = 'positive' if val > 0 else 'negative'
    return text, color


def fmt_delta_inverse(val, suffix=''):
    """Format delta where lower is better (spirals, gaps)."""
    if val == 0:
        return "0", 'neutral'
    sign = "+" if val > 0 else ""
    if isinstance(val, float):
        text = f"{sign}{val:.1f}{suffix}"
    else:
        text = f"{sign}{val}{suffix}"
    color = 'negative' if val > 0 else 'positive'  # Inverted
    return text, color


# =============================================================================
# POST-BENCHMARK MONTH DETECTION
# =============================================================================

def find_post_benchmark_months(daily_metrics: list) -> list:
    """
    Find months after benchmark period suitable for comparison.

    Filters:
    - Only months >= FIRST_POST_BENCHMARK_MONTH
    - Only months with >= MIN_DAYS_FOR_MONTH done days

    Returns list of (year, month) tuples sorted chronologically.
    """
    # Filter data after benchmark end
    post_data = [d for d in daily_metrics if d['date'] > BENCHMARK_END]

    if not post_data:
        return []

    # Get unique year-month combinations
    months_seen = set()
    for d in post_data:
        year_month = d['date'][:7]  # "YYYY-MM"
        if year_month >= FIRST_POST_BENCHMARK_MONTH:
            months_seen.add(year_month)

    # Convert to (year, month) tuples and sort
    result = []
    for ym in sorted(months_seen):
        year, month = int(ym[:4]), int(ym[5:7])
        result.append((year, month))

    return result


# =============================================================================
# VERDICT GENERATOR
# =============================================================================

def get_verdict(baseline: dict, best_month: dict, current: dict) -> tuple:
    """
    Generate verdict for current month performance.

    Returns (verdict_text, verdict_color)
    """
    beats_baseline_rate = current['done_rate'] >= baseline['done_rate']
    beats_baseline_volume = current['median_done'] >= baseline['median_done']
    beats_best_rate = current['done_rate'] >= best_month['done_rate']
    beats_best_volume = current['median_done'] >= best_month['median_done']

    if beats_best_rate and beats_best_volume:
        return "NEW PERSONAL BEST! Exceeds all benchmarks.", RL_COLORS['positive']
    elif beats_best_rate or beats_best_volume:
        return "Strong month! Approaching Best Month level.", RL_COLORS['current']
    elif beats_baseline_rate and beats_baseline_volume:
        return "Above Baseline. Good progress, aim higher.", RL_COLORS['current']
    elif beats_baseline_rate or beats_baseline_volume:
        return "Mixed results. Focus on consistency.", colors.HexColor('#F57C00')
    else:
        return "Below Baseline. Reset and recommit.", RL_COLORS['negative']


# =============================================================================
# MAIN REPORT GENERATOR
# =============================================================================

def generate_report(output_filename: str = None) -> Path:
    """
    Generate single-page landscape PDF report.
    """
    REPORTS_DIR.mkdir(exist_ok=True)

    # =========================================================================
    # LOAD AND ANALYZE DATA
    # =========================================================================
    print("Loading data...")
    raw_data = load_from_db()
    daily_metrics = calculate_honest_metrics(raw_data)

    print("Analyzing baseline...")
    baseline = analyze_anki(daily_metrics)

    print("Finding best month...")
    best_month = find_best_month(daily_metrics)

    # Find and filter post-benchmark months
    post_months = find_post_benchmark_months(daily_metrics)
    print(f"Found {len(post_months)} candidate months after benchmark")

    # Analyze each month, filter by minimum days
    monthly_data = []
    for year, month in post_months:
        month_metrics = analyze_month(daily_metrics, year, month)
        if month_metrics and month_metrics['done_days'] >= MIN_DAYS_FOR_MONTH:
            monthly_data.append(month_metrics)
            print(f"  + {year}-{month:02d}: {month_metrics['done_days']} done days")
        else:
            days = month_metrics['done_days'] if month_metrics else 0
            print(f"  - {year}-{month:02d}: {days} done days (skipped, < {MIN_DAYS_FOR_MONTH})")

    if not monthly_data:
        print("No complete months to compare. Generating benchmark-only report.")

    # =========================================================================
    # PREPARE CHART DATA
    # =========================================================================
    chart_periods = [
        {
            'name': 'baseline',
            'label': f"Baseline ({baseline['total_days']}d)",
            'color': COLORS['baseline'],
            'done_rate': baseline['done_rate'],
            'median_done': baseline['median_done'],
            'median_new_done': baseline['median_new_done'],
        },
        {
            'name': 'best_month',
            'label': f"Best: {best_month['name']}",
            'color': COLORS['best_month'],
            'done_rate': best_month['done_rate'],
            'median_done': best_month['median_done'],
            'median_new_done': best_month['median_new_done'],
        },
    ]

    # Add current months (use most recent one for main comparison)
    for m in monthly_data:
        month_label = datetime.strptime(m['name'], "%Y-%m").strftime("%b %Y")
        chart_periods.append({
            'name': m['name'],
            'label': month_label,
            'color': COLORS['current'],
            'done_rate': m['done_rate'],
            'median_done': m['median_done'],
            'median_new_done': m['median_new_done'],
        })

    # Generate chart
    print("Generating chart...")
    chart_buffer = create_comparison_chart(chart_periods)

    # =========================================================================
    # SETUP PDF - LANDSCAPE A4
    # =========================================================================
    print("Generating PDF...")
    if output_filename is None:
        output_filename = "anki_report.pdf"

    output_path = REPORTS_DIR / output_filename

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=landscape(A4),
        leftMargin=12*mm,
        rightMargin=12*mm,
        topMargin=10*mm,
        bottomMargin=10*mm
    )

    # =========================================================================
    # STYLES
    # =========================================================================
    styles = getSampleStyleSheet()

    styles['Title'].fontName = 'Helvetica-Bold'
    styles['Title'].fontSize = 22
    styles['Title'].alignment = TA_CENTER
    styles['Title'].spaceAfter = 2
    styles['Title'].textColor = colors.HexColor('#212121')

    styles.add(ParagraphStyle(
        name='Subtitle',
        fontName='Helvetica',
        fontSize=10,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#757575'),
        spaceAfter=8
    ))

    styles.add(ParagraphStyle(
        name='SectionHeader',
        fontName='Helvetica-Bold',
        fontSize=12,
        alignment=TA_LEFT,
        textColor=colors.HexColor('#424242'),
        spaceBefore=8,
        spaceAfter=4
    ))

    styles.add(ParagraphStyle(
        name='Verdict',
        fontName='Helvetica-Bold',
        fontSize=11,
        alignment=TA_CENTER,
        spaceBefore=4,
        spaceAfter=4
    ))

    styles.add(ParagraphStyle(
        name='Footer',
        fontName='Helvetica',
        fontSize=8,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#9E9E9E')
    ))

    styles.add(ParagraphStyle(
        name='Preamble',
        fontName='Helvetica',
        fontSize=8,
        alignment=TA_LEFT,
        textColor=colors.HexColor('#616161'),
        spaceAfter=6
    ))

    # =========================================================================
    # BUILD CONTENT
    # =========================================================================
    content = []

    # --- HEADER ---
    content.append(Paragraph("ANKI BENCHMARK REPORT", styles['Title']))

    subtitle = f"Benchmark: {baseline['start_date']} → {baseline['end_date']} ({baseline['total_days']} days, Sundays excluded)"
    content.append(Paragraph(subtitle, styles['Subtitle']))

    # --- PREAMBLE ---
    preamble = (
        "<b>Honest metrics:</b> Total = Learning + Review - Cheated (reviews &lt;1 sec excluded). "
        f"<b>Best month criteria:</b> ≥85% done rate, then max median. "
        f"<b>Best month:</b> {best_month['name']} ({best_month['done_rate']}% done, {best_month['median_done']} median)."
    )
    content.append(Paragraph(preamble, styles['Preamble']))

    # --- CHART ---
    chart_img = Image(chart_buffer, width=250*mm, height=75*mm)
    content.append(chart_img)
    content.append(Spacer(1, 6))

    # --- METRICS TABLE ---
    # Determine columns based on data
    if monthly_data:
        current = monthly_data[-1]  # Most recent month
        current_label = datetime.strptime(current['name'], "%Y-%m").strftime("%b %Y")

        # Calculate deltas vs best month
        delta_rate, delta_rate_color = fmt_delta(current['done_rate'] - best_month['done_rate'], '%')
        delta_median, delta_median_color = fmt_delta(current['median_done'] - best_month['median_done'])
        delta_new, delta_new_color = fmt_delta(current['median_new_done'] - best_month['median_new_done'])
        delta_spirals, delta_spirals_color = fmt_delta_inverse(current['spirals_warning'] - best_month['spirals_warning'])

        table_data = [
            ['Metric', 'Baseline', f"Best ({best_month['name']})", current_label, 'vs Best'],
            ['Done Rate', f"{baseline['done_rate']}%", f"{best_month['done_rate']}%", f"{current['done_rate']}%", delta_rate],
            ['Done Days', f"{baseline['done_days']}/{baseline['total_days']}", f"{best_month['done_days']}/{best_month['total_days']}", f"{current['done_days']}/{current['total_days']}", '-'],
            ['Median Cards', str(baseline['median_done']), str(best_month['median_done']), str(current['median_done']), delta_median],
            ['Median New', str(baseline['median_new_done']), str(best_month['median_new_done']), str(current['median_new_done']), delta_new],
            ['Longest Streak', f"{baseline['longest_streak']}d", f"{best_month['longest_streak']}d", f"{current['longest_streak']}d", '-'],
            ['Spirals (≥4d gap)', str(baseline['spirals_warning']), str(best_month['spirals_warning']), str(current['spirals_warning']), delta_spirals],
            ['Longest Gap', f"{baseline['longest_gap']['days']}d", f"{best_month['longest_gap']['days']}d", f"{current['longest_gap']['days']}d", '-'],
        ]
        col_widths = [75, 65, 65, 65, 50]

        # Color coding for delta column
        delta_colors = [None, delta_rate_color, None, delta_median_color, delta_new_color, None, delta_spirals_color, None]
    else:
        # No monthly data - just benchmark comparison
        table_data = [
            ['Metric', 'Baseline', f"Best ({best_month['name']})", 'Delta'],
            ['Done Rate', f"{baseline['done_rate']}%", f"{best_month['done_rate']}%", fmt_delta(best_month['done_rate'] - baseline['done_rate'], '%')[0]],
            ['Done Days', f"{baseline['done_days']}/{baseline['total_days']}", f"{best_month['done_days']}/{best_month['total_days']}", '-'],
            ['Median Cards', str(baseline['median_done']), str(best_month['median_done']), fmt_delta(best_month['median_done'] - baseline['median_done'])[0]],
            ['Median New', str(baseline['median_new_done']), str(best_month['median_new_done']), fmt_delta(best_month['median_new_done'] - baseline['median_new_done'])[0]],
            ['Longest Streak', f"{baseline['longest_streak']}d", f"{best_month['longest_streak']}d", '-'],
            ['Spirals (≥4d gap)', str(baseline['spirals_warning']), str(best_month['spirals_warning']), fmt_delta_inverse(best_month['spirals_warning'] - baseline['spirals_warning'])[0]],
        ]
        col_widths = [80, 70, 70, 55]
        delta_colors = None
        current = None

    table = Table(table_data, colWidths=col_widths)

    # Table styling
    table_style = [
        # Header row
        ('BACKGROUND', (0, 0), (-1, 0), RL_COLORS['header_bg']),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#37474F')),

        # Body
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),

        # First column bold
        ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
        ('TEXTCOLOR', (0, 1), (0, -1), colors.HexColor('#455A64')),

        # Alignment
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),

        # Borders
        ('LINEBELOW', (0, 0), (-1, 0), 1.5, RL_COLORS['border']),
        ('LINEBELOW', (0, 1), (-1, -2), 0.5, colors.HexColor('#E0E0E0')),
        ('LINEBELOW', (0, -1), (-1, -1), 1, RL_COLORS['border']),

        # Padding
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),

        # Alternating row colors
        ('BACKGROUND', (0, 2), (-1, 2), RL_COLORS['light_grey']),
        ('BACKGROUND', (0, 4), (-1, 4), RL_COLORS['light_grey']),
        ('BACKGROUND', (0, 6), (-1, 6), RL_COLORS['light_grey']),
    ]

    # Apply delta column colors
    if delta_colors and monthly_data:
        for row_idx, color_key in enumerate(delta_colors):
            if color_key and color_key in RL_COLORS:
                table_style.append(('TEXTCOLOR', (-1, row_idx + 1), (-1, row_idx + 1), RL_COLORS[color_key]))
                table_style.append(('FONTNAME', (-1, row_idx + 1), (-1, row_idx + 1), 'Helvetica-Bold'))

    table.setStyle(TableStyle(table_style))
    content.append(table)

    # --- VERDICT ---
    if current:
        verdict_text, verdict_color = get_verdict(baseline, best_month, current)
        verdict_style = ParagraphStyle(
            name='VerdictCustom',
            fontName='Helvetica-Bold',
            fontSize=11,
            alignment=TA_CENTER,
            textColor=verdict_color,
            spaceBefore=10,
            spaceAfter=4
        )
        content.append(Paragraph(f"{current_label}: {verdict_text}", verdict_style))

    # --- FOOTER ---
    content.append(Spacer(1, 8))
    footer_text = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')} | Honest metrics | Sundays excluded"
    content.append(Paragraph(footer_text, styles['Footer']))

    # =========================================================================
    # BUILD PDF
    # =========================================================================
    doc.build(content)

    print(f"\nReport generated: {output_path}")
    return output_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate Anki Benchmark PDF Report",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Generates a single-page landscape PDF containing:
  - Benchmark comparison: Baseline vs Best Month
  - Monthly tracking: all complete months after benchmark (auto-detected)

Examples:
    python generate_report.py                    # Generate report
    python generate_report.py -o custom.pdf      # Custom output filename
        """
    )
    parser.add_argument("-o", "--output", metavar="FILENAME",
                        help="Output filename (default: anki_report.pdf)")

    args = parser.parse_args()

    generate_report(output_filename=args.output)
