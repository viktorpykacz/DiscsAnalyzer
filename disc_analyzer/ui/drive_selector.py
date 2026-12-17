"""
Drive and Folder Selector component for DiscsAnalyzer.
Detects mounted drives and partitions (local, removable, USB, external),
displays capacity stats and usage progress bar, and provides a custom folder picker.
"""

from __future__ import annotations
import os
import tkinter as tk
from tkinter import filedialog
from typing import Callable, List, Optional
import customtkinter as ctk

from ..models import DriveInfo
from ..utils import get_system_drives, format_size
from ..theme import (
    COLOR_CARD_DARK,
    COLOR_BG_DARK,
    COLOR_TEXT_PRIMARY,
    COLOR_TEXT_SECONDARY,
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_GREEN,
    COLOR_ACCENT_RED,
    COLOR_ACCENT_ORANGE,
)


class DriveSelectorFrame(ctk.CTkFrame):
    """
    Header bar with drive selector, capacity indicator, custom folder picker,
    and scan action controls.
    """

    def __init__(
        self,
        master,
        on_start_scan: Callable[[str], None],
        on_stop_scan: Callable[[], None],
        **kwargs,
    ):
        super().__init__(master, fg_color=COLOR_CARD_DARK, corner_radius=8, **kwargs)
        self.on_start_scan = on_start_scan
        self.on_stop_scan = on_stop_scan

        self._drives: List[DriveInfo] = []
        self._selected_target: str = ""
        self._is_scanning: bool = False

        self._init_ui()
        self.refresh_drives()

    def _init_ui(self) -> None:
        # Top Row: Selector, Browse, Scan Buttons
        row1 = ctk.CTkFrame(self, fg_color="transparent")
        row1.pack(fill="x", padx=12, pady=(10, 6))

        lbl_target = ctk.CTkLabel(
            row1,
            text="Target:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=COLOR_TEXT_PRIMARY,
        )
        lbl_target.pack(side="left", padx=(0, 8))

        # Drive Dropdown
        self.drive_var = tk.StringVar()
        self.drive_dropdown = ctk.CTkOptionMenu(
            row1,
            variable=self.drive_var,
            values=["Detecting drives..."],
            command=self._on_drive_selected,
            width=260,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            dropdown_font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.drive_dropdown.pack(side="left", padx=(0, 6))

        # Refresh Drives Button
        self.btn_refresh_drives = ctk.CTkButton(
            row1,
            text="🔄",
            width=36,
            height=32,
            fg_color="#34495e",
            hover_color="#2c3e50",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            command=self.refresh_drives,
        )
        self.btn_refresh_drives.pack(side="left", padx=(0, 8))

        # Select Custom Folder Button
        self.btn_browse = ctk.CTkButton(
            row1,
            text="📁 Select Custom Folder",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color="#34495e",
            hover_color="#2c3e50",
            height=32,
            width=165,
            command=self._browse_custom_folder,
        )
        self.btn_browse.pack(side="left", padx=(0, 12))

        # Current Target Display Entry / Label
        self.entry_path = ctk.CTkEntry(
            row1,
            placeholder_text="Enter or select target path...",
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.entry_path.pack(side="left", fill="x", expand=True, padx=(0, 12))

        # Start Scan Button
        self.btn_scan = ctk.CTkButton(
            row1,
            text="▶ Start Scan",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            fg_color=COLOR_ACCENT_GREEN,
            hover_color="#27ae60",
            width=120,
            height=32,
            command=self._start_scan_clicked,
        )
        self.btn_scan.pack(side="right", padx=(4, 0))

        # Stop / Cancel Scan Button
        self.btn_stop = ctk.CTkButton(
            row1,
            text="⏹ Stop Scan",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            fg_color=COLOR_ACCENT_RED,
            hover_color="#c0392b",
            width=110,
            height=32,
            state="disabled",
            command=self.on_stop_scan,
        )
        self.btn_stop.pack(side="right", padx=(4, 0))

        # Bottom Row: Drive Usage Details & Progress Bar
        self.usage_card = ctk.CTkFrame(self, fg_color=COLOR_BG_DARK, corner_radius=6)
        self.usage_card.pack(fill="x", padx=12, pady=(0, 10))

        card_row = ctk.CTkFrame(self.usage_card, fg_color="transparent")
        card_row.pack(fill="x", padx=10, pady=(6, 4))

        self.lbl_drive_name = ctk.CTkLabel(
            card_row,
            text="Drive Usage:",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color=COLOR_TEXT_PRIMARY,
        )
        self.lbl_drive_name.pack(side="left")

        self.lbl_drive_stats = ctk.CTkLabel(
            card_row,
            text="Calculating drive statistics...",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=COLOR_TEXT_SECONDARY,
        )
        self.lbl_drive_stats.pack(side="right")

        self.drive_progress = ctk.CTkProgressBar(
            self.usage_card,
            height=10,
            corner_radius=5,
            progress_color=COLOR_ACCENT_BLUE,
        )
        self.drive_progress.pack(fill="x", padx=10, pady=(0, 8))
        self.drive_progress.set(0.0)

    def refresh_drives(self) -> None:
        """Scan system partitions and update dropdown."""
        self._drives = get_system_drives()
        options = []
        for d in self._drives:
            options.append(f"{d.mountpoint}  {d.label}  ({format_size(d.total_bytes)})")

        if not options:
            options = ["No drives detected"]

        self.drive_dropdown.configure(values=options)

        # Select first drive by default if no target selected
        if self._drives and not self._selected_target:
            self.drive_var.set(options[0])
            self._on_drive_selected(options[0])

    def _on_drive_selected(self, choice_text: str) -> None:
        """User selected a drive from dropdown."""
        for d in self._drives:
            if choice_text.startswith(d.mountpoint):
                self._selected_target = d.mountpoint
                self.entry_path.delete(0, tk.END)
                self.entry_path.insert(0, d.mountpoint)
                self._update_drive_usage_ui(d)
                break

    def _browse_custom_folder(self) -> None:
        """Open directory chooser dialog for custom scan path."""
        folder = filedialog.askdirectory(
            title="Select Folder to Analyze",
            initialdir=self._selected_target or "C:\\",
            parent=self,
        )
        if folder:
            norm_folder = os.path.normpath(folder)
            self._selected_target = norm_folder
            self.entry_path.delete(0, tk.END)
            self.entry_path.insert(0, norm_folder)
            # Find matching parent drive for stats
            matching_drive = self._find_drive_for_path(norm_folder)
            if matching_drive:
                self._update_drive_usage_ui(matching_drive, custom_path=norm_folder)
            else:
                self.lbl_drive_name.configure(text=f"Custom Folder: {norm_folder}")
                self.lbl_drive_stats.configure(text="Ready to scan")
                self.drive_progress.set(0.0)

    def _find_drive_for_path(self, path: str) -> Optional[DriveInfo]:
        """Find the mounted partition that contains the given path."""
        norm_path = os.path.abspath(path).upper()
        best_match: Optional[DriveInfo] = None
        best_len = -1
        for d in self._drives:
            d_mp = os.path.abspath(d.mountpoint).upper()
            if norm_path.startswith(d_mp) and len(d_mp) > best_len:
                best_match = d
                best_len = len(d_mp)
        return best_match

    def _update_drive_usage_ui(self, drive: DriveInfo, custom_path: Optional[str] = None) -> None:
        """Update the capacity stats and color-coded progress bar."""
        used_ratio = drive.percent_used / 100.0
        self.drive_progress.set(used_ratio)

        # Color coding based on disk occupancy
        if drive.percent_used >= 90.0:
            color = COLOR_ACCENT_RED
        elif drive.percent_used >= 75.0:
            color = COLOR_ACCENT_ORANGE
        else:
            color = COLOR_ACCENT_BLUE

        self.drive_progress.configure(progress_color=color)

        title = f"Folder: {custom_path} (on {drive.mountpoint})" if custom_path else f"Drive {drive.mountpoint} ({drive.label} - {drive.fstype})"
        self.lbl_drive_name.configure(text=title)

        stats_text = (
            f"Total: {format_size(drive.total_bytes)}   |   "
            f"Used: {format_size(drive.used_bytes)} ({drive.percent_used:.1f}%)   |   "
            f"Free: {format_size(drive.free_bytes)}"
        )
        self.lbl_drive_stats.configure(text=stats_text)

    def _start_scan_clicked(self) -> None:
        """Trigger scan callback with current target path."""
        path = self.entry_path.get().strip()
        if not path:
            tk.messagebox.showwarning("No Target", "Please select or enter a valid directory to scan.", parent=self)
            return

        if not os.path.exists(path):
            tk.messagebox.showerror("Path Not Found", f"The specified target does not exist:\n{path}", parent=self)
            return

        self.on_start_scan(path)

    def set_scanning_state(self, is_scanning: bool) -> None:
        """Update button enabled states during scan."""
        self._is_scanning = is_scanning
        if is_scanning:
            self.btn_scan.configure(state="disabled", text="Scanning...")
            self.btn_stop.configure(state="normal")
            self.btn_browse.configure(state="disabled")
            self.btn_refresh_drives.configure(state="disabled")
            self.drive_dropdown.configure(state="disabled")
            self.entry_path.configure(state="disabled")
        else:
            self.btn_scan.configure(state="normal", text="▶ Start Scan")
            self.btn_stop.configure(state="disabled")
            self.btn_browse.configure(state="normal")
            self.btn_refresh_drives.configure(state="normal")
            self.drive_dropdown.configure(state="normal")
            self.entry_path.configure(state="normal")

    def get_current_target(self) -> str:
        return self.entry_path.get().strip()
