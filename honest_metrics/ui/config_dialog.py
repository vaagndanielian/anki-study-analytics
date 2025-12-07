"""
Production-ready configuration dialog for Honest Metrics addon.

Features:
- Tabbed interface (Thresholds, Display, Best Month, About)
- QSpinBox with ranges, suffixes, tooltips
- QCheckBox for boolean options
- QComboBox for dropdown selections
- Restore Defaults, Cancel, Save buttons
"""

from aqt import mw
from aqt.qt import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QLabel, QSpinBox, QCheckBox, QComboBox, QGroupBox,
    QPushButton, QFormLayout, Qt, QFrame
)

from ..defaults import (
    DEFAULT_CONFIG,
    DAYS_TO_DISPLAY_OPTIONS,
    WEEKS_IN_HEATMAP_OPTIONS,
)


class HonestMetricsConfigDialog(QDialog):
    """Configuration dialog with tabbed interface."""

    def __init__(self, parent=None):
        super().__init__(parent or mw)
        self.setWindowTitle("Honest Metrics - Settings")
        self.setMinimumWidth(450)

        # Load current config
        self.config = self._load_config()

        # Setup UI
        self._setup_ui()

    def _load_config(self) -> dict:
        """Load configuration from addon manager."""
        try:
            addon_name = __name__.split('.')[0]
            config = mw.addonManager.getConfig(addon_name)
            if config:
                return {**DEFAULT_CONFIG, **config}
        except Exception:
            pass
        return DEFAULT_CONFIG.copy()

    def _setup_ui(self):
        """Setup the dialog UI with tabs."""
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # Tab widget
        self.tabs = QTabWidget()
        self.tabs.addTab(self._create_thresholds_tab(), "Thresholds")
        self.tabs.addTab(self._create_display_tab(), "Display")
        self.tabs.addTab(self._create_best_month_tab(), "Best Month")
        self.tabs.addTab(self._create_about_tab(), "About")
        layout.addWidget(self.tabs)

        # Separator
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator)

        # Buttons
        button_layout = QHBoxLayout()

        restore_btn = QPushButton("Restore Defaults")
        restore_btn.clicked.connect(self._restore_defaults)
        button_layout.addWidget(restore_btn)

        button_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Save")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._save_config)
        button_layout.addWidget(save_btn)

        layout.addLayout(button_layout)

    def _create_thresholds_tab(self) -> QWidget:
        """Create the Thresholds tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Cheating Detection group
        cheat_group = QGroupBox("Cheating Detection")
        cheat_layout = QFormLayout()

        # Fast threshold
        self.fast_threshold = QSpinBox()
        self.fast_threshold.setRange(100, 5000)
        self.fast_threshold.setSingleStep(100)
        self.fast_threshold.setSuffix(" ms")
        self.fast_threshold.setValue(self.config['fast_threshold_ms'])
        self.fast_threshold.setToolTip(
            "Reviews faster than this are considered cheated.\n"
            "Default: 1000ms (1 second)"
        )
        cheat_layout.addRow("Fast review threshold:", self.fast_threshold)

        # Cheat percentage threshold
        self.cheat_threshold = QSpinBox()
        self.cheat_threshold.setRange(50, 100)
        self.cheat_threshold.setSingleStep(5)
        self.cheat_threshold.setSuffix("%")
        self.cheat_threshold.setValue(self.config['cheat_threshold_pct'])
        self.cheat_threshold.setToolTip(
            "Days with this percentage of cheated reviews\n"
            "are marked as 'not honest'.\n"
            "Default: 80%"
        )
        cheat_layout.addRow("Cheat day threshold:", self.cheat_threshold)

        cheat_group.setLayout(cheat_layout)
        layout.addWidget(cheat_group)

        # Gap Analysis group
        gap_group = QGroupBox("Gap Analysis (Spirals)")
        gap_layout = QFormLayout()

        # Warning days
        self.spiral_warning = QSpinBox()
        self.spiral_warning.setRange(2, 14)
        self.spiral_warning.setSuffix(" days")
        self.spiral_warning.setValue(self.config['spiral_warning_days'])
        self.spiral_warning.setToolTip(
            "Gaps of this length or more are counted as warnings.\n"
            "Default: 4 days"
        )
        gap_layout.addRow("Warning threshold:", self.spiral_warning)

        # Serious days
        self.spiral_serious = QSpinBox()
        self.spiral_serious.setRange(3, 30)
        self.spiral_serious.setSuffix(" days")
        self.spiral_serious.setValue(self.config['spiral_serious_days'])
        self.spiral_serious.setToolTip(
            "Gaps of this length or more are counted as serious.\n"
            "Default: 7 days"
        )
        gap_layout.addRow("Serious threshold:", self.spiral_serious)

        gap_group.setLayout(gap_layout)
        layout.addWidget(gap_group)

        layout.addStretch()
        return tab

    def _create_display_tab(self) -> QWidget:
        """Create the Display tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Chart Settings group
        chart_group = QGroupBox("Chart Settings")
        chart_layout = QFormLayout()

        # Days to display
        self.days_to_display = QComboBox()
        for value, label in DAYS_TO_DISPLAY_OPTIONS:
            self.days_to_display.addItem(label, value)
        current_days = self.config['days_to_display']
        index = self.days_to_display.findData(current_days)
        if index >= 0:
            self.days_to_display.setCurrentIndex(index)
        self.days_to_display.setToolTip(
            "Number of days to show in the daily chart.\n"
            "Default: 90 days"
        )
        chart_layout.addRow("Daily chart range:", self.days_to_display)

        # Weeks in heatmap
        self.weeks_in_heatmap = QComboBox()
        for value, label in WEEKS_IN_HEATMAP_OPTIONS:
            self.weeks_in_heatmap.addItem(label, value)
        current_weeks = self.config['weeks_in_heatmap']
        index = self.weeks_in_heatmap.findData(current_weeks)
        if index >= 0:
            self.weeks_in_heatmap.setCurrentIndex(index)
        self.weeks_in_heatmap.setToolTip(
            "Number of weeks to show in the activity heatmap.\n"
            "Default: 52 weeks (1 year)"
        )
        chart_layout.addRow("Heatmap range:", self.weeks_in_heatmap)

        chart_group.setLayout(chart_layout)
        layout.addWidget(chart_group)

        # Day Exclusions group
        exclusions_group = QGroupBox("Day Exclusions")
        exclusions_layout = QVBoxLayout()

        self.exclude_sundays = QCheckBox("Exclude Sundays (planned rest day)")
        self.exclude_sundays.setChecked(self.config['exclude_sundays'])
        self.exclude_sundays.setToolTip(
            "When enabled, Sundays don't count as missed days\n"
            "and don't break streaks.\n"
            "Default: Enabled"
        )
        exclusions_layout.addWidget(self.exclude_sundays)

        exclusions_group.setLayout(exclusions_layout)
        layout.addWidget(exclusions_group)

        layout.addStretch()
        return tab

    def _create_best_month_tab(self) -> QWidget:
        """Create the Best Month tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Best Month Selection group
        best_month_group = QGroupBox("Best Month Selection Criteria")
        best_month_layout = QFormLayout()

        # Minimum done rate
        self.min_done_rate = QSpinBox()
        self.min_done_rate.setRange(50, 100)
        self.min_done_rate.setSingleStep(5)
        self.min_done_rate.setSuffix("%")
        self.min_done_rate.setValue(self.config['best_month_min_done_rate'])
        self.min_done_rate.setToolTip(
            "Minimum done rate for a month to be considered 'stable'.\n"
            "Only stable months can be selected as best month.\n"
            "Default: 85%"
        )
        best_month_layout.addRow("Minimum done rate:", self.min_done_rate)

        # Minimum days
        self.min_days = QSpinBox()
        self.min_days.setRange(5, 28)
        self.min_days.setSuffix(" days")
        self.min_days.setValue(self.config['min_days_for_month'])
        self.min_days.setToolTip(
            "Minimum number of done days for a valid month.\n"
            "Months with fewer done days are excluded.\n"
            "Default: 10 days"
        )
        best_month_layout.addRow("Minimum done days:", self.min_days)

        best_month_group.setLayout(best_month_layout)
        layout.addWidget(best_month_group)

        # Info label
        info_label = QLabel(
            "Best Month is the month with the highest median volume\n"
            "among months that meet the criteria above.\n\n"
            "It serves as a benchmark for comparing your performance."
        )
        info_label.setStyleSheet("color: #666; font-style: italic;")
        info_label.setWordWrap(True)
        layout.addWidget(info_label)

        layout.addStretch()
        return tab

    def _create_about_tab(self) -> QWidget:
        """Create the About tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Title
        title = QLabel("Honest Metrics")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)

        # Version
        version = QLabel("Version 1.0.0")
        version.setStyleSheet("color: #666;")
        layout.addWidget(version)

        layout.addSpacing(16)

        # Formula
        formula_group = QGroupBox("The Honest Formula")
        formula_layout = QVBoxLayout()

        formula_text = QLabel(
            "<b>Total = Learning + Review - Cheated</b>\n\n"
            "This formula provides an honest view of your study habits:\n"
            "• <b>Learning</b>: New cards studied\n"
            "• <b>Review</b>: Cards reviewed\n"
            "• <b>Cheated</b>: Cards answered in < 1 second\n"
            "• <b>Relearn</b>: Tracked separately (not in Total)"
        )
        formula_text.setTextFormat(Qt.TextFormat.RichText)
        formula_text.setWordWrap(True)
        formula_layout.addWidget(formula_text)

        formula_group.setLayout(formula_layout)
        layout.addWidget(formula_group)

        layout.addSpacing(16)

        # Author info
        author_label = QLabel("Created for honest spaced repetition tracking.")
        author_label.setStyleSheet("color: #666; font-style: italic;")
        layout.addWidget(author_label)

        layout.addStretch()
        return tab

    def _restore_defaults(self):
        """Restore all settings to defaults."""
        # Thresholds
        self.fast_threshold.setValue(DEFAULT_CONFIG['fast_threshold_ms'])
        self.cheat_threshold.setValue(DEFAULT_CONFIG['cheat_threshold_pct'])
        self.spiral_warning.setValue(DEFAULT_CONFIG['spiral_warning_days'])
        self.spiral_serious.setValue(DEFAULT_CONFIG['spiral_serious_days'])

        # Display
        index = self.days_to_display.findData(DEFAULT_CONFIG['days_to_display'])
        if index >= 0:
            self.days_to_display.setCurrentIndex(index)
        index = self.weeks_in_heatmap.findData(DEFAULT_CONFIG['weeks_in_heatmap'])
        if index >= 0:
            self.weeks_in_heatmap.setCurrentIndex(index)
        self.exclude_sundays.setChecked(DEFAULT_CONFIG['exclude_sundays'])

        # Best Month
        self.min_done_rate.setValue(DEFAULT_CONFIG['best_month_min_done_rate'])
        self.min_days.setValue(DEFAULT_CONFIG['min_days_for_month'])

    def _save_config(self):
        """Save configuration and close dialog."""
        config = {
            'fast_threshold_ms': self.fast_threshold.value(),
            'cheat_threshold_pct': self.cheat_threshold.value(),
            'spiral_warning_days': self.spiral_warning.value(),
            'spiral_serious_days': self.spiral_serious.value(),
            'days_to_display': self.days_to_display.currentData(),
            'weeks_in_heatmap': self.weeks_in_heatmap.currentData(),
            'exclude_sundays': self.exclude_sundays.isChecked(),
            'best_month_min_done_rate': self.min_done_rate.value(),
            'min_days_for_month': self.min_days.value(),
        }

        try:
            addon_name = __name__.split('.')[0]
            mw.addonManager.writeConfig(addon_name, config)
        except Exception as e:
            from aqt.utils import showWarning
            showWarning(f"Failed to save config: {str(e)}")
            return

        self.accept()


def show_config_dialog():
    """Show the configuration dialog."""
    dialog = HonestMetricsConfigDialog(mw)
    dialog.exec()
