"""
Context menu component for treeview and table rows in DiscsAnalyzer.
Provides options to Open in Explorer, Move to Recycle Bin, Copy Path, and Rescan.
"""

from __future__ import annotations
import tkinter as tk
from tkinter import messagebox
from typing import Callable, Optional

from ..utils import open_in_explorer, move_to_recycle_bin, format_size
from ..theme import COLOR_CARD_DARK, COLOR_TEXT_PRIMARY, COLOR_ACCENT_BLUE


class ActionContextMenu:
    """
    Reusable right-click context menu for filesystem items in Tkinter.
    """

    def __init__(
        self,
        parent: tk.Widget,
        on_delete_callback: Optional[Callable[[str], None]] = None,
        on_rescan_callback: Optional[Callable[[str], None]] = None,
    ):
        self.parent = parent
        self.on_delete_callback = on_delete_callback
        self.on_rescan_callback = on_rescan_callback

        self.menu = tk.Menu(
            parent,
            tearoff=0,
            bg=COLOR_CARD_DARK,
            fg=COLOR_TEXT_PRIMARY,
            activebackground=COLOR_ACCENT_BLUE,
            activeforeground="#ffffff",
            activeborderwidth=0,
            borderwidth=1,
            relief="solid",
            font=("Segoe UI", 9),
        )

        self._target_path: str = ""
        self._target_name: str = ""
        self._target_size: int = 0
        self._is_dir: bool = False

    def show(
        self,
        event: tk.Event,
        path: str,
        name: str,
        size: int = 0,
        is_dir: bool = False,
    ) -> None:
        """Populate and display the context menu at the cursor position."""
        self._target_path = path
        self._target_name = name
        self._target_size = size
        self._is_dir = is_dir

        self.menu.delete(0, tk.END)

        if not path:
            return

        # 1. Open in Explorer
        self.menu.add_command(
            label="  📂  Open in File Explorer",
            command=self._cmd_open_explorer,
        )

        # 2. Rescan folder if directory
        if self._is_dir and self.on_rescan_callback:
            self.menu.add_command(
                label="  🔄  Rescan This Folder",
                command=self._cmd_rescan,
            )

        self.menu.add_separator()

        # 3. Copy full path to clipboard
        self.menu.add_command(
            label="  📋  Copy Path",
            command=self._cmd_copy_path,
        )

        self.menu.add_separator()

        # 4. Move to Recycle Bin (safe deletion)
        self.menu.add_command(
            label="  🗑  Move to Recycle Bin",
            command=self._cmd_delete,
        )

        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _cmd_open_explorer(self) -> None:
        if not self._target_path:
            return
        try:
            open_in_explorer(self._target_path)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open in Explorer:\n{e}", parent=self.parent)

    def _cmd_copy_path(self) -> None:
        if not self._target_path:
            return
        try:
            self.parent.clipboard_clear()
            self.parent.clipboard_append(self._target_path)
        except Exception as e:
            messagebox.showwarning("Clipboard Error", f"Could not copy path: {e}", parent=self.parent)

    def _cmd_rescan(self) -> None:
        if self._target_path and self.on_rescan_callback:
            self.on_rescan_callback(self._target_path)

    def _cmd_delete(self) -> None:
        if not self._target_path:
            return

        item_type = "folder and all its contents" if self._is_dir else "file"
        size_str = format_size(self._target_size)

        confirmed = messagebox.askyesno(
            "Confirm Safe Deletion",
            f"Are you sure you want to move this {item_type} to the Windows Recycle Bin?\n\n"
            f"Name: {self._target_name}\n"
            f"Size: {size_str}\n"
            f"Path: {self._target_path}\n\n"
            "This item can be restored later from the Recycle Bin.",
            icon="warning",
            parent=self.parent,
        )

        if not confirmed:
            return

        try:
            move_to_recycle_bin(self._target_path)
        except Exception as err:
            messagebox.showerror(
                "Deletion Error",
                f"Failed to move item to Recycle Bin:\n{err}",
                parent=self.parent,
            )
            return

        # Notify parent view to update data structures and UI
        if self.on_delete_callback:
            self.on_delete_callback(self._target_path)
