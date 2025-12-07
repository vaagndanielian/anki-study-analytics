"""
Main window for Honest Metrics Dashboard.

Uses QDialog with embedded WebView to display the dashboard.
"""

from datetime import datetime
from typing import Optional

from aqt import mw
from aqt.qt import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QWidget, Qt, QSizePolicy
)
from aqt.webview import AnkiWebView
from aqt.utils import showInfo, showWarning

from ..analyzer import get_full_analysis
from ..defaults import DEFAULT_CONFIG
from .charts import (
    create_daily_chart,
    create_monthly_comparison,
    create_consistency_chart,
    create_heatmap,
    create_monthly_trend,
)


class HonestMetricsDashboard(QDialog):
    """Main dashboard window with WebView-based UI."""

    def __init__(self, parent=None):
        super().__init__(parent or mw)
        self.setWindowTitle("Honest Metrics Dashboard")
        self.setMinimumSize(1200, 800)
        self.resize(1200, 800)

        # Get config from addon manager
        self.config = self._load_config()

        # Setup UI
        self._setup_ui()

        # Load data
        self.refresh_data()

    def _load_config(self) -> dict:
        """Load configuration from addon manager."""
        try:
            config = mw.addonManager.getConfig(__name__.split('.')[0])
            if config:
                return {**DEFAULT_CONFIG, **config}
        except:
            pass
        return DEFAULT_CONFIG.copy()

    def _setup_ui(self):
        """Setup the dialog UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header bar
        header = QWidget()
        header.setStyleSheet("""
            QWidget {
                background-color: #FAFAFA;
                border-bottom: 1px solid #E4E4E7;
            }
        """)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 8, 16, 8)

        title = QLabel("Honest Metrics Dashboard")
        title.setStyleSheet("""
            QLabel {
                font-size: 16px;
                font-weight: bold;
                color: #18181B;
            }
        """)
        header_layout.addWidget(title)

        header_layout.addStretch()

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #71717A; font-size: 12px;")
        header_layout.addWidget(self.status_label)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #4F46E5;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #4338CA;
            }
            QPushButton:pressed {
                background-color: #3730A3;
            }
        """)
        refresh_btn.clicked.connect(self.refresh_data)
        header_layout.addWidget(refresh_btn)

        layout.addWidget(header)

        # WebView for dashboard
        self.webview = AnkiWebView(self)
        self.webview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.webview)

    def refresh_data(self):
        """Refresh data and regenerate dashboard."""
        if not mw.col:
            showWarning("Please open a collection first.")
            return

        self.status_label.setText("Loading...")

        try:
            # Get full analysis
            analysis = get_full_analysis(mw.col, self.config)

            if not analysis['baseline']:
                showInfo("No review data found in collection.")
                self.status_label.setText("No data")
                return

            # Generate HTML
            html = self._generate_html(analysis)

            # Load into webview
            self.webview.setHtml(html)

            # Update status
            timestamp = datetime.now().strftime("%H:%M:%S")
            self.status_label.setText(f"Updated: {timestamp}")

        except Exception as e:
            showWarning(f"Error loading data: {str(e)}")
            self.status_label.setText("Error")
            import traceback
            traceback.print_exc()

    def _generate_html(self, analysis: dict) -> str:
        """Generate the dashboard HTML."""
        baseline = analysis['baseline']
        best_month = analysis['best_month']
        current_month = analysis['current_month']
        daily_data = analysis['daily_data']
        all_months = analysis['all_months']

        # Generate charts
        daily_chart = create_daily_chart(daily_data, days=90)
        comparison_chart = create_monthly_comparison(baseline, best_month, current_month)
        consistency_chart = create_consistency_chart(baseline, best_month, current_month)
        heatmap_chart = create_heatmap(daily_data, weeks=52)
        trend_chart = create_monthly_trend(all_months)

        # Determine focus period for KPIs
        focus = current_month or best_month or baseline
        focus_name = "Current" if current_month else ("Best" if best_month else "Baseline")

        # Calculate deltas
        def calc_delta(current_val, baseline_val):
            if baseline_val == 0:
                return 0, ""
            delta = current_val - baseline_val
            sign = "+" if delta > 0 else ""
            return delta, f"{sign}{delta:.1f}"

        done_rate_delta, done_rate_delta_str = calc_delta(
            focus['done_rate'], baseline['done_rate']
        )
        median_delta, median_delta_str = calc_delta(
            focus['median_done'], baseline['median_done']
        )

        # Delta colors
        def delta_class(delta, invert=False):
            if delta == 0:
                return "neutral"
            is_good = delta > 0 if not invert else delta < 0
            return "positive" if is_good else "negative"

        # Format best month name
        best_month_label = ""
        if best_month:
            try:
                best_month_label = datetime.strptime(
                    best_month['month_name'][:7], "%Y-%m"
                ).strftime("%b %Y")
            except:
                best_month_label = best_month.get('month_name', 'N/A')

        # Build detailed metrics table rows
        def fmt_gap(period):
            if not period:
                return "-"
            gap = period.get('longest_gap', {})
            days = gap.get('days', 0)
            return f"{days}d" if days > 0 else "-"

        def fmt_best_day(period):
            if not period:
                return "-"
            bd = period.get('best_day', {})
            total = bd.get('total', 0)
            date = bd.get('date', '')
            if total and date:
                return f"{total} ({date})"
            return "-"

        metrics_rows = self._build_metrics_rows(baseline, best_month, current_month)

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background-color: #FAFAFA;
            color: #18181B;
            line-height: 1.5;
            padding: 24px;
        }}

        .dashboard {{
            max-width: 1400px;
            margin: 0 auto;
        }}

        /* KPI Cards */
        .kpi-row {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 16px;
            margin-bottom: 24px;
        }}

        .kpi-card {{
            background: white;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}

        .kpi-label {{
            font-size: 12px;
            font-weight: 600;
            color: #71717A;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 8px;
        }}

        .kpi-value {{
            font-size: 32px;
            font-weight: 700;
            color: #18181B;
            line-height: 1.2;
        }}

        .kpi-delta {{
            font-size: 13px;
            font-weight: 500;
            margin-top: 4px;
        }}

        .kpi-delta.positive {{ color: #10B981; }}
        .kpi-delta.negative {{ color: #EF4444; }}
        .kpi-delta.neutral {{ color: #71717A; }}

        .kpi-subtext {{
            font-size: 12px;
            color: #71717A;
            margin-top: 4px;
        }}

        /* Charts Grid */
        .charts-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 16px;
            margin-bottom: 24px;
        }}

        .chart-card {{
            background: white;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}

        .chart-card.full-width {{
            grid-column: span 2;
        }}

        .chart-card h3 {{
            font-size: 14px;
            font-weight: 600;
            color: #18181B;
            margin-bottom: 16px;
        }}

        .chart-card img {{
            width: 100%;
            height: auto;
        }}

        /* Metrics Table */
        .metrics-section {{
            background: white;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}

        .metrics-section h3 {{
            font-size: 14px;
            font-weight: 600;
            color: #18181B;
            margin-bottom: 16px;
        }}

        .metrics-table {{
            width: 100%;
            border-collapse: collapse;
        }}

        .metrics-table th,
        .metrics-table td {{
            padding: 12px 16px;
            text-align: left;
            border-bottom: 1px solid #E4E4E7;
        }}

        .metrics-table th {{
            font-size: 11px;
            font-weight: 600;
            color: #71717A;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            background: #FAFAFA;
        }}

        .metrics-table td {{
            font-size: 14px;
        }}

        .metrics-table td:not(:first-child) {{
            text-align: center;
        }}

        .metrics-table th:not(:first-child) {{
            text-align: center;
        }}

        .metrics-table tr:last-child td {{
            border-bottom: none;
        }}

        .delta-positive {{ color: #10B981; font-weight: 600; }}
        .delta-negative {{ color: #EF4444; font-weight: 600; }}

        /* Formula reminder */
        .formula {{
            background: #E0E7FF;
            border-radius: 6px;
            padding: 12px 16px;
            margin-bottom: 24px;
            font-size: 13px;
            color: #4F46E5;
        }}

        .formula code {{
            font-family: 'SF Mono', Monaco, monospace;
            font-weight: 600;
        }}
    </style>
</head>
<body>
    <div class="dashboard">
        <!-- Formula reminder -->
        <div class="formula">
            <code>Total = Learning + Review - Cheated</code>
            &nbsp;&nbsp;|&nbsp;&nbsp;
            Cheated = reviews &lt; 1 second
            &nbsp;&nbsp;|&nbsp;&nbsp;
            Sundays excluded
        </div>

        <!-- KPI Cards -->
        <div class="kpi-row">
            <div class="kpi-card">
                <div class="kpi-label">Done Rate</div>
                <div class="kpi-value">{focus['done_rate']:.1f}%</div>
                <div class="kpi-delta {delta_class(done_rate_delta)}">{done_rate_delta_str}% vs baseline</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Median Volume</div>
                <div class="kpi-value">{focus['median_done']:.0f}</div>
                <div class="kpi-delta {delta_class(median_delta)}">{median_delta_str} vs baseline</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Longest Streak</div>
                <div class="kpi-value">{focus['longest_streak']}d</div>
                <div class="kpi-subtext">Current: {focus.get('current_streak', 0)}d</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Focus Period</div>
                <div class="kpi-value">{focus_name}</div>
                <div class="kpi-subtext">{focus['done_days']}/{focus['total_days']} days done</div>
            </div>
        </div>

        <!-- Charts Grid -->
        <div class="charts-grid">
            <div class="chart-card full-width">
                <h3>Daily Reviews (Last 90 Days)</h3>
                {daily_chart}
            </div>

            <div class="chart-card">
                <h3>Volume Comparison</h3>
                {comparison_chart}
            </div>

            <div class="chart-card">
                <h3>Consistency Metrics</h3>
                {consistency_chart}
            </div>

            <div class="chart-card full-width">
                <h3>Activity Heatmap (Last Year)</h3>
                {heatmap_chart}
            </div>

            {f'''
            <div class="chart-card full-width">
                <h3>Monthly Trends</h3>
                {trend_chart}
            </div>
            ''' if trend_chart else ''}
        </div>

        <!-- Detailed Metrics Table -->
        <div class="metrics-section">
            <h3>Detailed Breakdown</h3>
            <table class="metrics-table">
                <thead>
                    <tr>
                        <th>Metric</th>
                        <th>Baseline</th>
                        <th>Best Month<br><small>({best_month_label})</small></th>
                        {"<th>Current</th>" if current_month else ""}
                    </tr>
                </thead>
                <tbody>
                    {metrics_rows}
                </tbody>
            </table>
        </div>
    </div>
</body>
</html>
"""
        return html

    def _build_metrics_rows(self, baseline, best_month, current_month) -> str:
        """Build HTML rows for metrics table."""
        rows = []

        metrics = [
            ('Done Rate', lambda p: f"{p['done_rate']:.1f}%" if p else "-"),
            ('Done / Total Days', lambda p: f"{p['done_days']} / {p['total_days']}" if p else "-"),
            ('Median (done days)', lambda p: f"{p['median_done']:.0f}" if p else "-"),
            ('Median (calendar)', lambda p: f"{p['median_all_days']:.0f}" if p else "-"),
            ('New Median (done)', lambda p: f"{p['median_new_done']:.0f}" if p else "-"),
            ('Longest Streak', lambda p: f"{p['longest_streak']}d" if p else "-"),
            ('Current Streak', lambda p: f"{p.get('current_streak', 0)}d" if p else "-"),
            ('Spirals (>=4d)', lambda p: str(p['spirals_warning']) if p else "-"),
            ('Spirals (>=7d)', lambda p: str(p['spirals_serious']) if p else "-"),
            ('Longest Gap', lambda p: f"{p['longest_gap']['days']}d" if p and p['longest_gap']['days'] > 0 else "-"),
            ('Total Cards', lambda p: f"{p['total_honest']:,}" if p else "-"),
            ('Best Day', lambda p: f"{p['best_day']['total']} ({p['best_day']['date']})" if p and p['best_day']['date'] else "-"),
        ]

        for name, fmt_fn in metrics:
            row = f"<tr><td>{name}</td>"
            row += f"<td>{fmt_fn(baseline)}</td>"
            row += f"<td>{fmt_fn(best_month)}</td>"
            if current_month:
                row += f"<td>{fmt_fn(current_month)}</td>"
            row += "</tr>"
            rows.append(row)

        return "\n".join(rows)
