#!/usr/bin/env python3
"""
Anki Benchmark PDF Report Generator

Premium minimalist design with comprehensive visualizations.
Vertical A4 Layout - Executive Summary Style.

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
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY

from analyze import (
    BENCHMARK_START, BENCHMARK_END,
    load_from_db, calculate_honest_metrics,
    analyze_anki, find_best_month, analyze_month,
)

PROJECT_ROOT = Path(__file__).parent
REPORTS_DIR = PROJECT_ROOT / "reports"

# =============================================================================
# PREMIUM COLOR PALETTE - 2025 Zinc & Indigo (Professional)
# =============================================================================

PALETTE = {
    'primary': '#18181B',       # Zinc 950 (Headings / Strong Text)
    'secondary': '#71717A',     # Zinc 500 (Subtext / Labels)
    'tertiary': '#A1A1AA',      # Zinc 400 (Borders / Grid)
    'accent': '#4F46E5',        # Indigo 600 (Primary Brand)
    'accent_light': '#E0E7FF',  # Indigo 100 (Backgrounds)
    'success': '#10B981',       # Emerald 500
    'success_bg': '#ECFDF5',    # Emerald 50
    'danger': '#EF4444',        # Red 500
    'danger_bg': '#FEF2F2',     # Red 50
    'surface': '#FFFFFF',       # White
    'surface_alt': '#FAFAFA',   # Zinc 50
    
    # Chart specific
    'chart_baseline': '#E4E4E7', # Zinc 200
    'chart_best': '#10B981',     # Emerald 500
    'chart_current': '#4F46E5',  # Indigo 600
}

RL = {
    'text': colors.HexColor(PALETTE['primary']),
    'text_light': colors.HexColor(PALETTE['secondary']),
    'accent': colors.HexColor(PALETTE['accent']),
    'accent_bg': colors.HexColor(PALETTE['accent_light']),
    'success': colors.HexColor(PALETTE['success']),
    'success_bg': colors.HexColor(PALETTE['success_bg']),
    'danger': colors.HexColor(PALETTE['danger']),
    'danger_bg': colors.HexColor(PALETTE['danger_bg']),
    'border': colors.HexColor(PALETTE['tertiary']),
    'surface': colors.HexColor(PALETTE['surface']),
    'surface_alt': colors.HexColor(PALETTE['surface_alt']),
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
    
    is_good = val > 0 if not invert else val < 0
    color = 'success' if is_good else 'danger'
    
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
        'text.color': PALETTE['primary'],
        'axes.labelcolor': PALETTE['secondary'],
        'axes.titlesize': 11,
        'axes.titleweight': 'bold',
        'axes.titlepad': 12,
        'axes.spines.top': False,
        'axes.spines.right': False,
        'axes.spines.left': False,
        'axes.spines.bottom': True,
        'axes.edgecolor': PALETTE['tertiary'],
        'xtick.color': PALETTE['secondary'],
        'ytick.color': PALETTE['secondary'],
        'grid.color': PALETTE['tertiary'],
        'grid.linestyle': '--',
        'grid.linewidth': 0.5,
        'grid.alpha': 0.4,
    })


def create_metric_chart(periods, metric_key, title, fmt='int', suffix=''):
    """Create single metric comparison chart."""
    setup_chart_style()

    fig, ax = plt.subplots(figsize=(7, 2.5), dpi=200) # Wider for vertical layout

    labels = [p['short'] for p in periods]
    values = [p[metric_key] for p in periods]
    colors_list = [p['color'] for p in periods]

    x = np.arange(len(labels))
    width = 0.4
    
    # Draw bars
    for i, (val, col) in enumerate(zip(values, colors_list)):
        ax.bar(x[i], val, width=width, color=col, zorder=3)
        
        # Value label
        label_text = f'{int(val)}{suffix}' if fmt == 'int' else f'{val:.1f}{suffix}'
        ax.text(x[i], val + (max(values)*0.05), label_text,
                ha='center', va='bottom', 
                fontsize=10, fontweight='bold', color=PALETTE['primary'])

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9, fontweight='medium')
    
    ax.set_yticks([])
    ax.set_title(title, loc='left')
    ax.set_ylim(0, max(values) * 1.25)
    ax.grid(False)
    
    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', transparent=True, dpi=200)
    plt.close(fig)
    buf.seek(0)
    return buf


def create_multi_metric_chart(periods, metrics, title):
    """Create grouped bar chart for multiple metrics."""
    setup_chart_style()

    fig, ax = plt.subplots(figsize=(7, 3), dpi=200) # Wider

    n_groups = len(metrics)
    n_bars = len(periods)
    
    total_width = 0.8
    bar_width = total_width / n_bars
    
    x = np.arange(n_groups)

    for i, p in enumerate(periods):
        offset = (i - n_bars/2 + 0.5) * bar_width
        values = [p[m['key']] for m in metrics]
        
        rects = ax.bar(x + offset, values, bar_width, 
                      label=p['short'], color=p['color'], zorder=3)

        for rect, val in zip(rects, values):
            if val == 0: continue
            label = f'{int(val)}'
            ax.text(rect.get_x() + rect.get_width()/2, rect.get_height() + 1,
                   label, ha='center', va='bottom', 
                   fontsize=8, fontweight='bold', color=PALETTE['secondary'])

    ax.set_xticks(x)
    ax.set_xticklabels([m['label'] for m in metrics], fontsize=10, fontweight='medium')
    
    ax.set_title(title, loc='left')
    ax.legend(loc='upper right', frameon=False, fontsize=9, ncol=n_bars)
    
    ax.set_ylim(0, max([max([p[m['key']] for m in metrics]) for p in periods]) * 1.2)
    ax.set_yticks([])
    ax.grid(False)

    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', transparent=True, dpi=200)
    plt.close(fig)
    buf.seek(0)
    return buf


def create_dashboard_charts(periods):
    """Create all dashboard charts."""
    charts = {}

    # 1. Done Rate (Not used in chart form in vertical layout, used in KPI cards)
    # But we keep it if we want to show history.
    
    # 2. Volume (Medians)
    charts['volume'] = create_multi_metric_chart(periods, [
        {'key': 'median_done', 'label': 'Median Cards\n(Active Days)'},
        {'key': 'median_new_done', 'label': 'New Cards\n(Active Days)'},
    ], 'VOLUME ANALYSIS')

    # 3. Consistency
    charts['consistency'] = create_multi_metric_chart(periods, [
        {'key': 'longest_streak', 'label': 'Longest Streak'},
        {'key': 'spirals_warning', 'label': 'Spirals (≥4d)'},
        {'key': 'longest_gap_days', 'label': 'Max Gap Days'},
    ], 'CONSISTENCY METRICS')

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
            'color': PALETTE['chart_baseline'],
            **baseline,
            'longest_gap_days': baseline['longest_gap']['days'],
        },
        {
            'label': f'Best\n({best_label})',
            'short': f'Best ({best_label})',
            'color': PALETTE['chart_best'],
            **best_month,
            'longest_gap_days': best_month['longest_gap']['days'],
        },
    ]

    current_label = None
    current_data = None
    if monthly_data:
        current_data = monthly_data[-1]
        current_label = fmt_month(current_data['name'])
        periods.append({
            'label': current_label,
            'short': current_label,
            'color': PALETTE['chart_current'],
            **current_data,
            'longest_gap_days': current_data['longest_gap']['days'],
        })

    # Generate charts
    print("Generating charts...")
    charts = create_dashboard_charts(periods)

    # Setup PDF - Portrait A4
    print("Generating PDF...")
    if output_filename is None:
        output_filename = "anki_report.pdf"

    output_path = REPORTS_DIR / output_filename

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4, # Portrait
        leftMargin=20*mm, rightMargin=20*mm,
        topMargin=20*mm, bottomMargin=20*mm
    )

    # Styles
    styles = getSampleStyleSheet()
    
    # Custom Styles
    style_title = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=26,
        textColor=RL['text'],
        alignment=TA_LEFT,
        spaceAfter=4
    )
    
    style_subtitle = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        textColor=RL['text_light'],
        alignment=TA_LEFT,
        spaceAfter=25
    )
    
    style_section = ParagraphStyle(
        'SectionHeader',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11,
        textColor=RL['text_light'],
        spaceBefore=20,
        spaceAfter=10,
        textTransform='uppercase',
        letterSpacing=1.5
    )

    # KPI Card Style
    def create_kpi_card(title, value, subtext, color_key='text'):
        """Create a KPI card table."""
        data = [
            [Paragraph(title.upper(), ParagraphStyle('KpiTitle', fontName='Helvetica-Bold', fontSize=8, textColor=RL['text_light'], leading=10))],
            [Paragraph(str(value), ParagraphStyle('KpiValue', fontName='Helvetica-Bold', fontSize=22, textColor=RL[color_key], leading=26))],
            [Paragraph(subtext, ParagraphStyle('KpiSub', fontName='Helvetica', fontSize=7, textColor=RL['text_light'], leading=9))]
        ]
        t = Table(data, colWidths=[40*mm])
        t.setStyle(TableStyle([
            ('TOPPADDING', (0,0), (-1,-1), 1),
            ('BOTTOMPADDING', (0,0), (-1,-1), 1),
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ]))
        return t

    content = []

    # === HEADER ===
    content.append(Paragraph("Anki Benchmark Report", style_title))
    content.append(Paragraph(
        f"Generated on {datetime.now().strftime('%B %d, %Y')} • {BENCHMARK_START} to {BENCHMARK_END}",
        style_subtitle
    ))

    # === KPI ROW ===
    # We show the CURRENT month's KPIs if available, else Best Month
    target_data = current_data if current_data else best_month
    target_name = current_label if current_data else f"Best ({best_label})"
    
    # Calculate deltas for KPIs
    d_rate = target_data['done_rate']
    d_rate_delta = d_rate - baseline['done_rate']
    d_rate_str, d_rate_col = fmt_delta(d_rate_delta, '%')
    
    d_vol = target_data['median_done']
    d_vol_delta = d_vol - baseline['median_done']
    d_vol_str, d_vol_col = fmt_delta(d_vol_delta)
    
    d_streak = target_data['longest_streak']
    
    kpi1 = create_kpi_card("Done Rate", f"{d_rate}%", f"{d_rate_str} vs Baseline", d_rate_col or 'text')
    kpi2 = create_kpi_card("Median Volume", f"{d_vol}", f"{d_vol_str} vs Baseline", d_vol_col or 'text')
    kpi3 = create_kpi_card("Longest Streak", f"{d_streak}d", "Consecutive Days")
    kpi4 = create_kpi_card("Focus Month", target_name, "Current Period")

    kpi_table = Table([[kpi1, kpi2, kpi3, kpi4]], colWidths=[42.5*mm]*4)
    kpi_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 2),
    ]))
    content.append(kpi_table)
    content.append(Spacer(1, 10))
    
    # Separator
    content.append(Table([['']], colWidths=[170*mm], style=TableStyle([('LINEBELOW', (0,0), (-1,-1), 1, RL['border'])])))


    # === CHARTS ===
    content.append(Paragraph("Performance Trends", style_section))
    
    img_vol = Image(charts['volume'], width=170*mm, height=75*mm)
    content.append(img_vol)
    
    content.append(Spacer(1, 10))
    
    img_consist = Image(charts['consistency'], width=170*mm, height=75*mm)
    content.append(img_consist)


    # === DETAILED METRICS TABLE ===
    content.append(Paragraph("Detailed Breakdown", style_section))

    # --- Table Data Preparation ---
    def gap_str(p):
        g = p['longest_gap']
        return f"{g['days']}d" if g['days'] > 0 else "—"

    def best_day_str(p):
        bd = p['best_day']
        return f"{bd['total']}" if bd['date'] else "—"

    # Deltas
    deltas = {}
    if current_data:
        c, b = current_data, best_month
        deltas['done_rate'] = fmt_delta(c['done_rate'] - b['done_rate'], '%')
        deltas['median_done'] = fmt_delta(c['median_done'] - b['median_done'])
        deltas['median_new'] = fmt_delta(c['median_new_done'] - b['median_new_done'])
        deltas['streak'] = fmt_delta(c['longest_streak'] - b['longest_streak'])
        deltas['spirals_w'] = fmt_delta(c['spirals_warning'] - b['spirals_warning'], invert=True)
        deltas['spirals_s'] = fmt_delta(c['spirals_serious'] - b['spirals_serious'], invert=True)
        deltas['gap'] = fmt_delta(c['longest_gap']['days'] - b['longest_gap']['days'], invert=True)

    # Headers
    headers = ['METRIC', f'Baseline\n({baseline_dur})', f'Best Month\n({best_label})']
    if current_data:
        headers += [f'{current_label}\n(Current)', 'Δ Best']

    # Rows
    def row(label, key_or_fn, delta_key=None, fmt_fn=str):
        r = [label]
        for p in ([baseline, best_month] + ([current_data] if current_data else [])):
            val = key_or_fn(p) if callable(key_or_fn) else p[key_or_fn]
            r.append(fmt_fn(val) if not callable(key_or_fn) else val)
        if current_data and delta_key:
            r.append(deltas[delta_key][0])
        elif current_data:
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
    if current_data:
        col_widths = [60*mm, 30*mm, 30*mm, 30*mm, 20*mm]
    else:
        col_widths = [80*mm, 45*mm, 45*mm]
    
    table = Table(table_data, colWidths=col_widths, hAlign='LEFT')

    # Table Style
    style_cmds = [
        # Header
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 8),
        ('TEXTCOLOR', (0, 0), (-1, 0), RL['text']),
        ('BACKGROUND', (0, 0), (-1, 0), RL['surface_alt']),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('TOPPADDING', (0, 0), (-1, 0), 10),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('ALIGN', (0, 0), (0, 0), 'LEFT'),
        
        # Body
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('TEXTCOLOR', (0, 1), (-1, -1), RL['text']),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 8),
        ('TOPPADDING', (0, 1), (-1, -1), 8),
        
        # Borders
        ('LINEBELOW', (0, 0), (-1, -1), 0.5, RL['border']),
        ('LINEABOVE', (0, 0), (-1, 0), 0.5, RL['border']),
    ]

    # Color deltas
    if current_data:
        delta_col = len(headers) - 1
        for i, key in enumerate(['done_rate', None, 'median_done', None, 'median_new', None,
                                  'streak', 'spirals_w', 'spirals_s', 'gap', None, None], start=1):
            if key and deltas.get(key) and deltas[key][1]:
                style_cmds.append(('TEXTCOLOR', (delta_col, i), (delta_col, i), RL[deltas[key][1]]))
                style_cmds.append(('FONTNAME', (delta_col, i), (delta_col, i), 'Helvetica-Bold'))

    table.setStyle(TableStyle(style_cmds))
    content.append(table)
    
    # === VERDICT ===
    if current_data:
        c = current_data
        b_rate = c['done_rate'] >= best_month['done_rate']
        b_vol = c['median_done'] >= best_month['median_done']
        base_rate = c['done_rate'] >= baseline['done_rate']
        base_vol = c['median_done'] >= baseline['median_done']

        if b_rate and b_vol:
            verdict, v_color, v_bg = "OUTSTANDING PERFORMANCE", RL['success'], RL['success_bg']
            msg = "You have set a new personal best in both consistency and volume."
        elif b_rate or b_vol:
            verdict, v_color, v_bg = "STRONG PROGRESS", RL['accent'], RL['accent_bg']
            msg = "You are approaching your best month metrics. Keep pushing."
        elif base_rate and base_vol:
            verdict, v_color, v_bg = "GOOD TRAJECTORY", RL['accent'], RL['accent_bg']
            msg = "You are performing above your long-term baseline."
        else:
            verdict, v_color, v_bg = "NEEDS ATTENTION", RL['danger'], RL['danger_bg']
            msg = "Metrics have fallen below baseline. Consider adjusting your schedule."

        # Verdict Card
        v_data = [
            [Paragraph(verdict, ParagraphStyle('VTitle', fontName='Helvetica-Bold', fontSize=10, textColor=v_color))],
            [Paragraph(msg, ParagraphStyle('VMsg', fontName='Helvetica', fontSize=9, textColor=RL['text']))]
        ]
        v_table = Table(v_data, colWidths=[170*mm])
        v_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), v_bg),
            ('TOPPADDING', (0,0), (-1,-1), 12),
            ('BOTTOMPADDING', (0,0), (-1,-1), 12),
            ('LEFTPADDING', (0,0), (-1,-1), 15),
            ('ROUNDEDCORNERS', [10, 10, 10, 10]), # ReportLab doesn't support this easily on tables, but background helps
        ]))
        content.append(Spacer(1, 20))
        content.append(v_table)

    doc.build(content)
    print(f"\n✓ Report: {output_path}")
    return output_path


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("-o", "--output", help="Output filename")
    args = parser.parse_args()
    generate_report(args.output)
