"""
Main Window for DiscsAnalyzer.
Coordinates DriveSelector, DirectoryTreeView, TopFilesView, background scanner thread,
queue-based real-time feedback, and safe deletion synchronizations.
"""

from __future__ import annotations
import os
import queue
import threading
import tkinter as tk
import tkinter.messagebox
import tkinter.ttk as ttk
from typing import Optional
import customtkinter as ctk

from ..models import ScanProgress, ScanResult
from ..scanner import DiskScanner
from ..utils import format_size, format_time, truncate_path
from ..theme import (
    setup_dark_theme,
    COLOR_BG_DARK,
    COLOR_CARD_DARK,
    COLOR_TEXT_PRIMARY,
    COLOR_TEXT_SECONDARY,
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_GREEN,
    COLOR_ACCENT_RED,
    COLOR_ACCENT_ORANGE,
)
from .drive_selector import DriveSelectorFrame
from .tree_view import DirectoryTreeView
from .top_files_view import TopFilesView


class MainWindow(ctk.CTk):
    """
    Main Application Window for DiscsAnalyzer.
    """

    def __init__(self):
        super().__init__()

        self.title("DiscsAnalyzer - Modern Windows Disk Space Analyzer")
        self.geometry("1280x820")
        self.minsize(980, 640)

        # Apply dark theme
        setup_dark_theme(self)

        # Scanning State
        self._update_queue = queue.Queue()
        self._cancel_event = threading.Event()
        self._scanner: Optional[DiskScanner] = None
        self._is_scanning: bool = False
        self._total_size: int = 0
        self._total_files: int = 0
        self._total_dirs: int = 0
        self._current_view_mode = "split"

        # Build UI layout
        self._build_ui()

        # Handle window close cleanly
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        # Top Container: Header Title & Drive Selector
        header_container = ctk.CTkFrame(self, fg_color="transparent")
        header_container.pack(fill="x", padx=14, pady=(12, 6))

        # Title Bar
        title_row = ctk.CTkFrame(header_container, fg_color="transparent")
        title_row.pack(fill="x", pady=(0, 6))

        app_title = ctk.CTkLabel(
            title_row,
            text="💽 DiscsAnalyzer",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#ffffff",
        )
        app_title.pack(side="left")

        app_subtitle = ctk.CTkLabel(
            title_row,
            text="High-performance disk space inspection & space hog finder",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=COLOR_TEXT_SECONDARY,
        )
        app_subtitle.pack(side="left", padx=(12, 0), pady=(3, 0))

        # View Mode Toggle on right
        self.view_segmented = ctk.CTkSegmentedButton(
            title_row,
            values=["◫ Split View", "📁 Directory Tree", "🔥 Top 100 Files"],
            command=self._on_view_mode_changed,
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.view_segmented.set("◫ Split View")
        self.view_segmented.pack(side="right")

        # Drive & Folder Selector Frame
        self.drive_selector = DriveSelectorFrame(
            header_container,
            on_start_scan=self.start_scan,
            on_stop_scan=self.stop_scan,
        )
        self.drive_selector.pack(fill="x")

        # Central Workspace: PanedWindow for Split View / Tab Switching
        self.workspace_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.workspace_frame.pack(fill="both", expand=True, padx=14, pady=4)

        # PanedWindow container
        self.paned_window = ttk.PanedWindow(self.workspace_frame, orient="horizontal")
        self.paned_window.pack(fill="both", expand=True)

        # Views
        self.tree_view = DirectoryTreeView(
            self.paned_window,
            on_item_deleted=self._on_tree_item_deleted,
            on_rescan_folder=self.start_scan,
        )
        self.top_files_view = TopFilesView(
            self.paned_window,
            on_item_deleted=self._on_top_file_deleted,
        )

        # Add both to PanedWindow initially (Split View)
        self.paned_window.add(self.tree_view, weight=3)
        self.paned_window.add(self.top_files_view, weight=2)

        # Bottom Container: Real-Time Status Bar & Feedback
        self._build_status_bar()

    def _build_status_bar(self) -> None:
        status_card = ctk.CTkFrame(self, fg_color=COLOR_CARD_DARK, corner_radius=6, height=36)
        status_card.pack(fill="x", padx=14, pady=(6, 12))

        # Left: Status badge & current path
        left_box = ctk.CTkFrame(status_card, fg_color="transparent")
        left_box.pack(side="left", fill="x", expand=True, padx=10, pady=5)

        self.lbl_status_badge = ctk.CTkLabel(
            left_box,
            text="● READY",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color=COLOR_ACCENT_GREEN,
            width=85,
            anchor="w",
        )
        self.lbl_status_badge.pack(side="left")

        self.lbl_current_path = ctk.CTkLabel(
            left_box,
            text="Ready to scan. Select a drive or custom folder and click 'Start Scan'.",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=COLOR_TEXT_SECONDARY,
            anchor="w",
        )
        self.lbl_current_path.pack(side="left", fill="x", expand=True, padx=(8, 0))

        # Right: Real-time scan statistics
        right_box = ctk.CTkFrame(status_card, fg_color="transparent")
        right_box.pack(side="right", padx=10, pady=5)

        self.lbl_count_stats = ctk.CTkLabel(
            right_box,
            text="Files: 0  |  Folders: 0",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=COLOR_TEXT_PRIMARY,
        )
        self.lbl_count_stats.pack(side="left", padx=8)

        self.lbl_size_stats = ctk.CTkLabel(
            right_box,
            text="Size: 0 B",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color=COLOR_TEXT_PRIMARY,
        )
        self.lbl_size_stats.pack(side="left", padx=8)

        self.lbl_time_stats = ctk.CTkLabel(
            right_box,
            text="Elapsed: 00:00",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=COLOR_TEXT_SECONDARY,
        )
        self.lbl_time_stats.pack(side="left", padx=(8, 0))

    def _on_view_mode_changed(self, mode: str) -> None:
        """Switch between Split View, Tree Only, and Top 100 Only."""
        # Remove widgets from paned window
        for pane in self.paned_window.panes():
            self.paned_window.forget(pane)

        if mode == "◫ Split View":
            self.paned_window.add(self.tree_view, weight=3)
            self.paned_window.add(self.top_files_view, weight=2)
        elif mode == "📁 Directory Tree":
            self.paned_window.add(self.tree_view, weight=1)
        elif mode == "🔥 Top 100 Files":
            self.paned_window.add(self.top_files_view, weight=1)

    def start_scan(self, target_path: str) -> None:
        """Initiate asynchronous scan on target_path."""
        if self._is_scanning:
            return

        if not os.path.exists(target_path):
            tk.messagebox.showerror("Error", f"Path not found: {target_path}", parent=self)
            return

        self._is_scanning = True
        self._cancel_event.clear()
        while not self._update_queue.empty():
            try:
                self._update_queue.get_nowait()
            except queue.Empty:
                break

        self.drive_selector.set_scanning_state(True)
        self.lbl_status_badge.configure(text="● SCANNING...", text_color=COLOR_ACCENT_ORANGE)
        self.lbl_current_path.configure(text=f"Scanning {target_path}...")
        self.lbl_count_stats.configure(text="Files: 0  |  Folders: 0")
        self.lbl_size_stats.configure(text="Size: 0 B")
        self.lbl_time_stats.configure(text="Elapsed: 00:00")

        # Launch scanner on background thread
        self._scanner = DiskScanner(target_path, self._update_queue, self._cancel_event)
        self._scanner.start()

        # Schedule queue monitoring
        self.after(50, self._process_queue)

    def stop_scan(self) -> None:
        """Signal background scanner to cancel."""
        if self._is_scanning and self._cancel_event:
            self._cancel_event.set()
            self.lbl_status_badge.configure(text="● STOPPING...", text_color=COLOR_ACCENT_RED)
            self.lbl_current_path.configure(text="Cancelling scan, preparing partial results...")

    def _process_queue(self) -> None:
        """Poll thread-safe queue for progress messages and completion results."""
        has_more = True
        while has_more:
            try:
                msg = self._update_queue.get_nowait()
                if isinstance(msg, ScanProgress):
                    self._handle_scan_progress(msg)
                elif isinstance(msg, ScanResult):
                    self._handle_scan_result(msg)
                    return
            except queue.Empty:
                has_more = False

        if self._is_scanning:
            self.after(50, self._process_queue)

    def _handle_scan_progress(self, progress: ScanProgress) -> None:
        """Update status bar with live progress feedback."""
        trunc_p = truncate_path(progress.current_path, 60)
        self.lbl_current_path.configure(text=trunc_p)
        self.lbl_count_stats.configure(text=f"Files: {progress.files_count:,}  |  Folders: {progress.dirs_count:,}")
        self.lbl_size_stats.configure(text=f"Size: {format_size(progress.total_size)}")
        self.lbl_time_stats.configure(text=f"Elapsed: {format_time(progress.elapsed_time)}")

    def _handle_scan_result(self, result: ScanResult) -> None:
        """Scan completed or cancelled."""
        self._is_scanning = False
        self.drive_selector.set_scanning_state(False)

        if result.error_message:
            self.lbl_status_badge.configure(text="● ERROR", text_color=COLOR_ACCENT_RED)
            self.lbl_current_path.configure(text=f"Error: {result.error_message}")
            tk.messagebox.showerror("Scan Error", f"Failed to complete scan:\n{result.error_message}", parent=self)
            return

        self._total_size = result.total_size
        self._total_files = result.total_files
        self._total_dirs = result.total_dirs

        time_str = f"{result.elapsed_time:.1f}s"
        if result.cancelled:
            self.lbl_status_badge.configure(text="● CANCELLED", text_color=COLOR_ACCENT_RED)
            self.lbl_current_path.configure(text=f"Scan cancelled after {time_str}. Partial results displayed.")
        else:
            self.lbl_status_badge.configure(text="● COMPLETED", text_color=COLOR_ACCENT_GREEN)
            self.lbl_current_path.configure(text=f"Scan completed in {time_str}.")

        self.lbl_count_stats.configure(text=f"Files: {result.total_files:,}  |  Folders: {result.total_dirs:,}")
        self.lbl_size_stats.configure(text=f"Size: {format_size(result.total_size)}")
        self.lbl_time_stats.configure(text=f"Duration: {format_time(result.elapsed_time)}")

        # Populate Views
        if result.root_node is not None:
            self.tree_view.populate(result.root_node)
        self.top_files_view.populate(result.top_files)

    def _on_tree_item_deleted(self, deleted_path: str, deleted_size: int, is_dir: bool) -> None:
        """
        Invoked when an item is deleted in DirectoryTreeView.
        Synchronizes TopFilesView and status bar totals.
        """
        self._total_size = max(0, self._total_size - deleted_size)
        self.lbl_size_stats.configure(text=f"Size: {format_size(self._total_size)}")

        # Remove from TopFilesView if present (silently: no callback back into this window)
        self.top_files_view.remove_files_under_path(deleted_path)

        item_name = os.path.basename(deleted_path) or deleted_path
        self.lbl_current_path.configure(
            text=f"Moved to Recycle Bin: {item_name} ({format_size(deleted_size)})"
        )

    def _on_top_file_deleted(self, deleted_path: str, deleted_size: int, is_dir: bool) -> None:
        """
        Invoked when an item is deleted in TopFilesView.
        Synchronizes DirectoryTreeView and status bar totals.
        """
        self._total_size = max(0, self._total_size - deleted_size)
        self.lbl_size_stats.configure(text=f"Size: {format_size(self._total_size)}")

        # Remove from DirectoryTreeView (silently: no callback back into this window)
        self.tree_view.remove_path(deleted_path, notify=False)

        item_name = os.path.basename(deleted_path) or deleted_path
        self.lbl_current_path.configure(
            text=f"Moved to Recycle Bin: {item_name} ({format_size(deleted_size)})"
        )

    def _on_close(self) -> None:
        """Cleanup running background thread before exiting."""
        if self._is_scanning:
            self.stop_scan()
        self.destroy()
