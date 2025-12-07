"""
Honest Metrics - Anki Statistics Addon

Provides a comprehensive dashboard for tracking study metrics using the
"Honest Metrics" formula: Total = Learning + Review - Cheated

Features:
- Real-time analysis from Anki's revlog table
- Daily/Monthly/All-time statistics
- Streak and gap tracking
- Interactive charts and visualizations
- Configurable thresholds

Access via: Tools > Honest Metrics Dashboard
"""

from aqt import mw, gui_hooks
from aqt.qt import QAction
from aqt.utils import qconnect

__version__ = "1.0.0"
__author__ = "Anki Analytics"

# Addon name for config access
ADDON_NAME = __name__.split('.')[0] if '.' in __name__ else __name__


def show_dashboard():
    """Show the Honest Metrics Dashboard."""
    if not mw.col:
        from aqt.utils import showWarning
        showWarning("Please open a collection first.")
        return

    from .ui.main_window import HonestMetricsDashboard
    dialog = HonestMetricsDashboard(mw)
    dialog.exec()


def show_config():
    """Show the configuration dialog."""
    from .ui.config_dialog import show_config_dialog
    show_config_dialog()


def setup_menu():
    """Add menu item to Tools menu."""
    action = QAction("Honest Metrics Dashboard", mw)
    action.setShortcut("Ctrl+Shift+H")
    qconnect(action.triggered, show_dashboard)
    mw.form.menuTools.addAction(action)


def setup_config():
    """Register the custom config dialog with addon manager."""
    mw.addonManager.setConfigAction(__name__.split('.')[0], show_config)


# Initialize addon when main window loads
gui_hooks.main_window_did_init.append(setup_menu)
gui_hooks.main_window_did_init.append(setup_config)
