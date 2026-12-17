"""
Theme and styling configuration for DiscsAnalyzer.
Integrates CustomTkinter dark palette with standard ttk widgets (Treeview, Scrollbars).
"""

import tkinter.ttk as ttk
import customtkinter as ctk


# CustomTkinter Dark Palette Constants
COLOR_BG_DARK = "#1a1a1a"          # Main window background
COLOR_CARD_DARK = "#242424"        # Card / panel background
COLOR_CARD_HOVER = "#2d2d2d"       # Card / element hover background
COLOR_TEXT_PRIMARY = "#ffffff"     # Main text
COLOR_TEXT_SECONDARY = "#a0a0a0"   # Subtle text / details
COLOR_ACCENT_BLUE = "#1f6aa5"      # Accent primary
COLOR_ACCENT_HOVER = "#144870"     # Accent hover
COLOR_ACCENT_GREEN = "#2ecc71"     # Start / Success
COLOR_ACCENT_RED = "#e74c3c"       # Danger / Stop / Delete
COLOR_ACCENT_ORANGE = "#e67e22"    # Warning / high usage
COLOR_BORDER = "#333333"           # Borders / Separators
COLOR_ROW_ALT = "#272727"          # Alternate tree rows


def setup_dark_theme(root_window) -> None:
    """
    Configure CustomTkinter and ttk.Style for a unified modern dark appearance.
    """
    # 1. Configure CustomTkinter
    ctk.set_appearance_mode("Dark")
    ctk.set_default_color_theme("blue")

    # 2. Configure TTK Style
    style = ttk.Style(root_window)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    # Treeview Widget Style
    style.configure(
        "Treeview",
        background=COLOR_CARD_DARK,
        foreground=COLOR_TEXT_PRIMARY,
        fieldbackground=COLOR_CARD_DARK,
        borderwidth=0,
        highlightthickness=0,
        rowheight=28,
        font=("Segoe UI", 10),
    )

    style.map(
        "Treeview",
        background=[("selected", COLOR_ACCENT_BLUE)],
        foreground=[("selected", "#ffffff")],
    )

    # Treeview Headings Style
    style.configure(
        "Treeview.Heading",
        background=COLOR_BG_DARK,
        foreground="#dcdcdc",
        relief="flat",
        borderwidth=1,
        font=("Segoe UI", 10, "bold"),
        padding=(8, 6),
    )

    style.map(
        "Treeview.Heading",
        background=[("active", COLOR_CARD_HOVER), ("pressed", "#383838")],
        foreground=[("active", "#5dade2"), ("pressed", "#ffffff")],
    )

    # TTK Scrollbars Style
    style.configure(
        "Vertical.TScrollbar",
        background="#3c3c3c",
        troughcolor=COLOR_BG_DARK,
        bordercolor=COLOR_BG_DARK,
        arrowcolor="#aaaaaa",
        relief="flat",
        width=12,
    )
    style.map(
        "Vertical.TScrollbar",
        background=[("active", "#555555"), ("pressed", "#666666")],
    )

    style.configure(
        "Horizontal.TScrollbar",
        background="#3c3c3c",
        troughcolor=COLOR_BG_DARK,
        bordercolor=COLOR_BG_DARK,
        arrowcolor="#aaaaaa",
        relief="flat",
        width=12,
    )
    style.map(
        "Horizontal.TScrollbar",
        background=[("active", "#555555"), ("pressed", "#666666")],
    )
