#!/usr/bin/env python3
"""
Anki Benchmark PDF Report Generator

Premium minimalist design with comprehensive visualizations.
Multiple charts + unified comparison table.

Usage:
    python generate_report.py
    python generate_report.py -o custom.pdf
"""

import io
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT

from analyze import (
    BENCHMARK_START, BENCHMARK_END,
    load_from_db, calculate_honest_metrics,
    analyze_anki, find_best_month, analyze_month,
)

PROJECT_ROOT = Path(__file__).parent
REPORTS_DIR = PROJECT_ROOT / "reports"

# =============================================================================
# PREMIUM COLOR PALETTE - 2025 Modern Minimal
# =============================================================================

PALETTE = {
    'baseline': '#90A4AE',      # Blue Grey 300
    'best': '#66BB6A',          # Green 400
    'current': '#42A5F5',       # Blue 400
    'accent': '#FF7043',        # Deep Orange 400
    'text': '#37474F',          # Blue Grey 800
    'text_light': '#78909C',    # Blue Grey 400
    'positive': '#43A047',      # Green 600
    'negative': '#E53935',      # Red 600
    'grid': '#ECEFF1',          # Blue Grey 50
    'bg': '#FFFFFF',
}

RL = {
    'positive': colors.HexColor('#43A047'),
    'negative': colors.HexColor('#E53935'),
    'header': colors.HexColor('#ECEFF1'),
    'section': colors.HexColor('#E3F2FD'),
    'border': colors.HexColor('#CFD8DC'),
    'text': colors.HexColor('#37474F'),
    'text_light': colors.HexColor('#78909C'),
}

# =============================================================================
# CONFIG
# =============================================================================

MIN_DAYS_FOR_MONTH = 7
FIRST_POST_BENCHMARK_MONTH = "2025-11"


# =============================================================================
# HELPERS
# =============================================================================

def fmt_month(ym: str) -> str:
    """'2023-08' -> 'Aug 2023'"""
    return datetime.strptime(ym, "%Y-%m").strftime("%b %Y")


def fmt_duration(start: str, end: str) -> str:
    """Calculate duration in years/months."""
    s = datetime.strptime(start, "%Y-%m-%d")
    e = datetime.strptime(end, "%Y-%m-%d")
    months = (e.year - s.year) * 12 + (e.month - s.month)
    y, m = months // 12, months % 12
    if y and m:
        return f"{y}y {m}m"
    return f"{y}y" if y else f"{m}m"


def fmt_delta(val, suffix='', invert=False):
    """Format delta with color key."""
    if val == 0:
        return "—", None
    color = ('negative' if val > 0 else 'positive') if invert else ('positive' if val > 0 else 'negative')
    sign = "+" if val > 0 else ""
    text = f"{sign}{val:.1f}{suffix}" if isinstance(val, float) else f"{sign}{val}{suffix}"
    return text, color


def find_post_benchmark_months(daily_metrics):
    """Find months after benchmark."""
    post = [d for d in daily_metrics if d['date'] > BENCHMARK_END]
    if not post:
        return []
    months = set(d['date'][:7] for d in post if d['date'][:7] >= FIRST_POST_BENCHMARK_MONTH)
    return [(int(m[:4]), int(m[5:7])) for m in sorted(months)]


# =============================================================================
# CHART GENERATORS - Premium Style
# =============================================================================

def setup_chart_style():
    """Configure matplotlib for premium minimal look."""
    plt.rcParams.update({
        'font.family': 'sans-serif',
        'font.sans-serif': ['Helvetica Neue', 'Arial', 'sans-serif'],
        'font.size': 9,
        'axes.titlesize': 11,
        'axes.titleweight': 'medium',
        'axes.labelsize': 9,
        'axes.spines.top': False,
        'axes.spines.right': False,
        'axes.linewidth': 0.5,
        'axes.edgecolor': '#CFD8DC',
        'xtick.major.width': 0.5,
        'ytick.major.width': 0.5,
        'grid.linewidth': 0.5,
        'grid.alpha': 0.3,
    })


def create_metric_chart(periods, metric_key, title, fmt='int', suffix=''):
    """Create single metric comparison chart."""
    setup_chart_style()

    fig, ax = plt.subplots(figsize=(3.2, 2.2), dpi=150)

    labels = [p['label'] for p in periods]
    values = [p[metric_key] for p in periods]
    colors_list = [p['color'] for p in periods]

    x = np.arange(len(labels))
    bars = ax.bar(x, values, width=0.6, color=colors_list, edgecolor='white', linewidth=1.5)

    # Value labels
    for bar, val in zip(bars, values):
        label = f'{int(val)}{suffix}' if fmt == 'int' else f'{val:.1f}{suffix}'
        ax.annotate(label, xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                   xytext=(0, 4), textcoords="offset points",
                   ha='center', va='bottom', fontsize=10, fontweight='bold',
                   color=PALETTE['text'])

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8, color=PALETTE['text_light'])
    ax.set_title(title, pad=10, color=PALETTE['text'], fontweight='medium')
    ax.set_ylim(0, max(values) * 1.25)
    ax.yaxis.grid(True, linestyle='-', alpha=0.2)
    ax.set_axisbelow(True)
    ax.tick_params(axis='y', colors=PALETTE['text_light'], labelsize=8)

    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', facecolor='white', dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf


def create_multi_metric_chart(periods, metrics, title):
    """Create grouped bar chart for multiple metrics."""
    setup_chart_style()

    fig, ax = plt.subplots(figsize=(4.5, 2.5), dpi=150)

    n_groups = len(metrics)
    n_bars = len(periods)
    bar_width = 0.7 / n_bars

    x = np.arange(n_groups)

    for i, p in enumerate(periods):
        offset = (i - n_bars/2 + 0.5) * bar_width
        values = [p[m['key']] for m in metrics]
        bars = ax.bar(x + offset, values, bar_width, label=p['label'],
                     color=p['color'], edgecolor='white', linewidth=0.8)

        for bar, val in zip(bars, values):
            label = f'{int(val)}' if val == int(val) else f'{val:.0f}'
            ax.annotate(label, xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                       xytext=(0, 2), textcoords="offset points",
                       ha='center', va='bottom', fontsize=7, fontweight='bold',
                       color=PALETTE['text'])

    ax.set_xticks(x)
    ax.set_xticklabels([m['label'] for m in metrics], fontsize=9, color=PALETTE['text'])
    ax.set_title(title, pad=12, color=PALETTE['text'], fontweight='medium', fontsize=11)
    ax.yaxis.grid(True, linestyle='-', alpha=0.2)
    ax.set_axisbelow(True)
    ax.legend(loc='upper right', fontsize=8, frameon=False)
    ax.tick_params(axis='y', colors=PALETTE['text_light'], labelsize=8)

    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', facecolor='white', dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf


def create_dashboard_charts(periods):
    """Create all dashboard charts."""
    charts = {}

    # 1. Done Rate (single metric, important)
    charts['done_rate'] = create_metric_chart(periods, 'done_rate', 'Done Rate', fmt='float', suffix='%')

    # 2. Median Cards comparison
    charts['medians'] = create_multi_metric_chart(periods, [
        {'key': 'median_done', 'label': 'Median\n(done days)'},
        {'key': 'median_new_done', 'label': 'Median New\n(done days)'},
    ], 'Volume per Done Day')

    # 3. Consistency metrics
    charts['consistency'] = create_multi_metric_chart(periods, [
        {'key': 'longest_streak', 'label': 'Streak'},
        {'key': 'spirals_warning', 'label': 'Spirals\n(≥4d)'},
        {'key': 'longest_gap_days', 'label': 'Max Gap'},
    ], 'Consistency')

    # 4. Total volume
    charts['total'] = create_metric_chart(periods, 'total_honest', 'Total Cards', fmt='int')

    return charts


# =============================================================================
# MAIN GENERATOR
# =============================================================================

def generate_report(output_filename=None):
    """Generate premium PDF report."""
    REPORTS_DIR.mkdir(exist_ok=True)

    # Load data
    print("Loading data...")
    raw = load_from_db()
    daily = calculate_honest_metrics(raw)

    print("Analyzing...")
    baseline = analyze_anki(daily)
    best_month = find_best_month(daily)

    # Post-benchmark
    post_months = find_post_benchmark_months(daily)
    monthly_data = []
    for y, m in post_months:
        data = analyze_month(daily, y, m)
        if data and data['done_days'] >= MIN_DAYS_FOR_MONTH:
            monthly_data.append(data)
            print(f"  + {y}-{m:02d}: {data['done_days']} done days")

    # Prepare periods for charts
    baseline_dur = fmt_duration(baseline['start_date'], baseline['end_date'])
    best_label = fmt_month(best_month['name'])

    periods = [
        {
            'label': f'Baseline\n({baseline_dur})',
            'short': 'Baseline',
            'color': PALETTE['baseline'],
            **baseline,
            'longest_gap_days': baseline['longest_gap']['days'],
        },
        {
            'label': f'Best\n({best_label})',
            'short': f'Best ({best_label})',
            'color': PALETTE['best'],
            **best_month,
            'longest_gap_days': best_month['longest_gap']['days'],
        },
    ]

    current_label = None
    if monthly_data:
        curr = monthly_data[-1]
        current_label = fmt_month(curr['name'])
        periods.append({
            'label': current_label,
            'short': current_label,
            'color': PALETTE['current'],
            **curr,
            'longest_gap_days': curr['longest_gap']['days'],
        })

    # Generate charts
    print("Generating charts...")
    charts = create_dashboard_charts(periods)

    # Setup PDF - Landscape A4
    print("Generating PDF...")
    if output_filename is None:
        output_filename = "anki_report.pdf"

    output_path = REPORTS_DIR / output_filename

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=landscape(A4),
        leftMargin=12*mm, rightMargin=12*mm,
        topMargin=10*mm, bottomMargin=10*mm
    )

    # Styles
    styles = getSampleStyleSheet()
    styles['Title'].fontSize = 24
    styles['Title'].fontName = 'Helvetica'
    styles['Title'].textColor = RL['text']
    styles['Title'].spaceAfter = 2
    styles['Title'].alignment = TA_CENTER

    styles.add(ParagraphStyle('Subtitle', fontName='Helvetica', fontSize=9,
                               textColor=RL['text_light'], alignment=TA_CENTER, spaceAfter=12))
    styles.add(ParagraphStyle('SectionTitle', fontName='Helvetica-Bold', fontSize=11,
                               textColor=RL['text'], spaceBefore=8, spaceAfter=6))
    styles.add(ParagraphStyle('Footer', fontName='Helvetica', fontSize=7,
                               textColor=RL['text_light'], alignment=TA_CENTER))
    styles.add(ParagraphStyle('Verdict', fontName='Helvetica-Bold', fontSize=12,
                               alignment=TA_CENTER, spaceBefore=8))

    content = []

    # === HEADER ===
    content.append(Paragraph("ANKI BENCHMARK", styles['Title']))
    content.append(Paragraph(
        f"{BENCHMARK_START} → {BENCHMARK_END}  •  Sundays excluded  •  Honest metrics",
        styles['Subtitle']
    ))

    # === CHARTS ROW ===
    # Create chart images
    img_done = Image(charts['done_rate'], width=75*mm, height=52*mm)
    img_medians = Image(charts['medians'], width=95*mm, height=55*mm)
    img_consist = Image(charts['consistency'], width=95*mm, height=55*mm)

    # Charts in table layout
    chart_table = Table([[img_done, img_medians, img_consist]],
                        colWidths=[78*mm, 98*mm, 98*mm])
    chart_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    content.append(chart_table)
    content.append(Spacer(1, 6))

    # === COMPARISON TABLE ===
    content.append(Paragraph("DETAILED METRICS", styles['SectionTitle']))

    # Build table data
    def gap_str(p):
        g = p['longest_gap']
        return f"{g['days']}d" if g['days'] > 0 else "—"

    def best_day_str(p):
        bd = p['best_day']
        return f"{bd['total']}" if bd['date'] else "—"

    # Deltas
    deltas = {}
    if monthly_data:
        c, b = monthly_data[-1], best_month
        deltas['done_rate'] = fmt_delta(c['done_rate'] - b['done_rate'], '%')
        deltas['median_done'] = fmt_delta(c['median_done'] - b['median_done'])
        deltas['median_new'] = fmt_delta(c['median_new_done'] - b['median_new_done'])
        deltas['streak'] = fmt_delta(c['longest_streak'] - b['longest_streak'])
        deltas['spirals_w'] = fmt_delta(c['spirals_warning'] - b['spirals_warning'], invert=True)
        deltas['spirals_s'] = fmt_delta(c['spirals_serious'] - b['spirals_serious'], invert=True)
        deltas['gap'] = fmt_delta(c['longest_gap']['days'] - b['longest_gap']['days'], invert=True)

    # Column headers
    headers = ['', f'Baseline ({baseline_dur})', f'Best ({best_label})']
    if monthly_data:
        headers += [current_label, 'Δ Best']

    # Data
    def row(label, key_or_fn, delta_key=None, fmt_fn=str):
        r = [label]
        for p in ([baseline, best_month] + ([monthly_data[-1]] if monthly_data else [])):
            val = key_or_fn(p) if callable(key_or_fn) else p[key_or_fn]
            r.append(fmt_fn(val) if not callable(key_or_fn) else val)
        if monthly_data and delta_key:
            r.append(deltas[delta_key][0])
        elif monthly_data:
            r.append('—')
        return r

    table_data = [
        headers,
        row('Done Rate', lambda p: f"{p['done_rate']}%", 'done_rate'),
        row('Done / Total Days', lambda p: f"{p['done_days']} / {p['total_days']}"),
        row('Median (done days)', 'median_done', 'median_done'),
        row('Median (calendar)', 'median_all_days'),
        row('New Median (done)', 'median_new_done', 'median_new'),
        row('New Median (calendar)', 'median_new_calendar'),
        row('Longest Streak', lambda p: f"{p['longest_streak']}d", 'streak'),
        row('Spirals ≥4d', 'spirals_warning', 'spirals_w'),
        row('Spirals ≥7d', 'spirals_serious', 'spirals_s'),
        row('Longest Gap', gap_str, 'gap'),
        row('Total Cards', lambda p: f"{p['total_honest']:,}"),
        row('Best Day', best_day_str),
    ]

    # Column widths
    if monthly_data:
        col_widths = [75, 65, 60, 55, 45]
    else:
        col_widths = [80, 75, 75]

    table = Table(table_data, colWidths=col_widths)

    # Style
    style_cmds = [
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 0), (-1, 0), RL['header']),
        ('TEXTCOLOR', (0, 0), (-1, -1), RL['text']),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LINEBELOW', (0, 0), (-1, 0), 1, RL['border']),
        ('LINEBELOW', (0, -1), (-1, -1), 1, RL['border']),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, RL['header']]),
    ]

    # Color deltas
    if monthly_data:
        delta_col = len(headers) - 1
        for i, key in enumerate(['done_rate', None, 'median_done', None, 'median_new', None,
                                  'streak', 'spirals_w', 'spirals_s', 'gap', None, None], start=1):
            if key and deltas.get(key) and deltas[key][1]:
                style_cmds.append(('TEXTCOLOR', (delta_col, i), (delta_col, i), RL[deltas[key][1]]))
                style_cmds.append(('FONTNAME', (delta_col, i), (delta_col, i), 'Helvetica-Bold'))

    table.setStyle(TableStyle(style_cmds))
    content.append(table)

    # === VERDICT ===
    if monthly_data:
        c = monthly_data[-1]
        b_rate = c['done_rate'] >= best_month['done_rate']
        b_vol = c['median_done'] >= best_month['median_done']
        base_rate = c['done_rate'] >= baseline['done_rate']
        base_vol = c['median_done'] >= baseline['median_done']

        if b_rate and b_vol:
            verdict, v_color = "NEW PERSONAL BEST", RL['positive']
        elif b_rate or b_vol:
            verdict, v_color = "Strong month — approaching best", colors.HexColor('#1976D2')
        elif base_rate and base_vol:
            verdict, v_color = "Above baseline — good progress", colors.HexColor('#1976D2')
        else:
            verdict, v_color = "Below baseline — refocus needed", RL['negative']

        v_style = ParagraphStyle('V', fontName='Helvetica-Bold', fontSize=11,
                                  alignment=TA_CENTER, textColor=v_color, spaceBefore=10)
        content.append(Paragraph(f"{current_label}: {verdict}", v_style))

    # === FOOTER ===
    content.append(Spacer(1, 8))
    content.append(Paragraph(
        f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}  •  Total = Learning + Review − Cheated  •  Best month: ≥85% done rate, max median",
        styles['Footer']
    ))

    doc.build(content)
    print(f"\n✓ Report: {output_path}")
    return output_path


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("-o", "--output", help="Output filename")
    args = parser.parse_args()
    generate_report(args.output)
