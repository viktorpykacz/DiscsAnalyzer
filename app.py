"""
DiscsAnalyzer - Modern Windows Disk Space Analyzer
Entry point for the application.
"""

import sys
from disc_analyzer.ui.main_window import MainWindow


def main():
    """Launch the DiscsAnalyzer desktop application."""
    app = MainWindow()
    app.mainloop()


if __name__ == "__main__":
    main()
