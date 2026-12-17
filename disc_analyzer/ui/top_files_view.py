"""
Top 100 Largest Files View component.
Displays a flat table of the 100 largest files found across the scanned path.
Allows instant space hog identification, sorting, opening in Explorer, and safe deletion.
"""

from __future__ import annotations
import os
import tkinter as tk
import tkinter.messagebox
import tkinter.ttk as ttk
from typing import Optional, Callable, List, Dict
import customtkinter as ctk

from ..models import FileInfo
from ..utils import format_size, get_file_icon, open_in_explorer
from ..theme import (
    COLOR_CARD_DARK,
    COLOR_BG_DARK,
    COLOR_TEXT_PRIMARY,
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_RED,
)
from .context_menu import ActionContextMenu


class TopFilesView(ctk.CTkFrame):
    """
    Flat list displaying the Top 100 Largest Files found anywhere in the scanned target.
    """

    def __init__(
        self,
        master,
        on_item_deleted: Optional[Callable[[str, int, bool], None]] = None,
        **kwargs,
    ):
        super().__init__(master, fg_color=COLOR_CARD_DARK, corner_radius=6, **kwargs)
        self.on_item_deleted_callback = on_item_deleted

        self._files: List[FileInfo] = []
        self._iid_to_file: Dict[str, FileInfo] = {}
        self._path_to_iid: Dict[str, str] = {}
        self._sort_col: str = "size"
        self._sort_reverse: bool = True

        self._init_ui()

    def _init_ui(self) -> None:
        toolbar = ctk.CTkFrame(self, fg_color="transparent", height=32)
        toolbar.pack(fill="x", padx=10, pady=(8, 4))

        title_lbl = ctk.CTkLabel(
            toolbar,
            text="🔥 Top 100 Largest Space Hogs",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=COLOR_TEXT_PRIMARY,
        )
        title_lbl.pack(side="left")

        # Action buttons
        self.btn_delete = ctk.CTkButton(
            toolbar,
            text="🗑 Recycle Bin",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            fg_color=COLOR_ACCENT_RED,
            hover_color="#c0392b",
            width=110,
            height=28,
            command=self.delete_selected,
        )
        self.btn_delete.pack(side="right", padx=(4, 0))

        self.btn_open = ctk.CTkButton(
            toolbar,
            text="📂 Open in Explorer",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color="#34495e",
            hover_color="#2c3e50",
            width=130,
            height=28,
            command=self.open_selected_in_explorer,
        )
        self.btn_open.pack(side="right", padx=(4, 4))

        # Container for Treeview and scrollbars
        table_container = tk.Frame(self, bg=COLOR_CARD_DARK)
        table_container.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        columns = ("rank", "name", "size", "ext", "path")
        self.tree = ttk.Treeview(
            table_container,
            columns=columns,
            show="headings",
            selectmode="browse",
            style="Treeview",
        )

        self.tree.heading("rank", text="#", anchor="center", command=lambda: self._sort_by("rank"))
        self.tree.heading("name", text="File Name", anchor="w", command=lambda: self._sort_by("name"))
        self.tree.heading("size", text="Size", anchor="e", command=lambda: self._sort_by("size"))
        self.tree.heading("ext", text="Type", anchor="center", command=lambda: self._sort_by("ext"))
        self.tree.heading("path", text="Full Path", anchor="w", command=lambda: self._sort_by("path"))

        self.tree.column("rank", width=45, minwidth=40, anchor="center", stretch=False)
        self.tree.column("name", width=260, minwidth=180, stretch=True)
        self.tree.column("size", width=110, minwidth=90, anchor="e", stretch=False)
        self.tree.column("ext", width=70, minwidth=60, anchor="center", stretch=False)
        self.tree.column("path", width=400, minwidth=250, stretch=True)

        vsb = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview, style="Vertical.TScrollbar")
        hsb = ttk.Scrollbar(table_container, orient="horizontal", command=self.tree.xview, style="Horizontal.TScrollbar")
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        table_container.grid_rowconfigure(0, weight=1)
        table_container.grid_columnconfigure(0, weight=1)

        # Bind events
        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<Button-3>", self._on_right_click)

        # Context Menu
        self.context_menu = ActionContextMenu(
            self.tree,
            on_delete_callback=self._handle_context_delete,
        )

    def populate(self, files: List[FileInfo]) -> None:
        """Populate the table with the top files."""
        self.clear()
        self._files = list(files)
        self._refresh_table()

    def _refresh_table(self) -> None:
        """Clear and re-render the rows with current sorting."""
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._iid_to_file.clear()
        self._path_to_iid.clear()

        for idx, f in enumerate(self._files, start=1):
            iid = f"top_{idx}_{id(f)}"
            icon = get_file_icon(f.name, is_dir=False)
            ext_label = f.extension.upper().lstrip(".") or "FILE"

            self.tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    idx,
                    f" {icon} {f.name}",
                    format_size(f.size),
                    ext_label,
                    f.path,
                ),
            )
            self._iid_to_file[iid] = f
            self._path_to_iid[f.path] = iid

    def get_selected_file(self) -> Optional[FileInfo]:
        """Return the FileInfo for the currently selected row."""
        selected = self.tree.selection()
        if not selected:
            return None
        return self._iid_to_file.get(selected[0])

    def open_selected_in_explorer(self) -> None:
        """Open the selected file highlighted in File Explorer."""
        f = self.get_selected_file()
        if f:
            try:
                open_in_explorer(f.path)
            except Exception as e:
                tk.messagebox.showerror("Error", f"Could not open path:\n{e}", parent=self)

    def delete_selected(self) -> None:
        """Safely delete selected file to Recycle Bin."""
        f = self.get_selected_file()
        if not f:
            tk.messagebox.showinfo("Select Item", "Please select a file to delete.", parent=self)
            return

        confirmed = tk.messagebox.askyesno(
            "Confirm Safe Deletion",
            f"Are you sure you want to move this file to the Windows Recycle Bin?\n\n"
            f"Name: {f.name}\n"
            f"Size: {format_size(f.size)}\n"
            f"Path: {f.path}\n\n"
            "This item can be restored from the Recycle Bin if needed.",
            icon="warning",
            parent=self,
        )

        if not confirmed:
            return

        from ..utils import move_to_recycle_bin
        try:
            move_to_recycle_bin(f.path)
        except Exception as err:
            tk.messagebox.showerror(
                "Deletion Error",
                f"Failed to move file to Recycle Bin:\n{err}",
                parent=self,
            )
            return

        self._handle_context_delete(f.path)

    def _handle_context_delete(self, deleted_path: str) -> None:
        """Remove deleted file from top files list and notify parent."""
        deleted_path = os.path.normpath(deleted_path)
        found_file = None
        for f in self._files:
            if os.path.normpath(f.path) == deleted_path:
                found_file = f
                break

        if found_file:
            self._files.remove(found_file)
            self._refresh_table()
            if self.on_item_deleted_callback:
                self.on_item_deleted_callback(deleted_path, found_file.size, False)

    def remove_files_under_path(self, removed_path: str) -> None:
        """
        Called when a file or folder is deleted in the treeview.
        Removes that file, or any files in Top 100 that were inside that folder.
        Does not call on_item_deleted: the caller already accounted for the deletion.
        """
        removed_path = os.path.normpath(removed_path)
        norm_prefix = removed_path.rstrip("\\/") + os.sep
        to_remove = [
            f for f in self._files
            if os.path.normpath(f.path) == removed_path
            or os.path.normpath(f.path).startswith(norm_prefix)
        ]
        if to_remove:
            for f in to_remove:
                self._files.remove(f)
            self._refresh_table()

    def _on_double_click(self, event) -> None:
        self.open_selected_in_explorer()

    def _on_right_click(self, event) -> None:
        row_iid = self.tree.identify_row(event.y)
        if row_iid:
            self.tree.selection_set(row_iid)
            f = self._iid_to_file.get(row_iid)
            if f:
                self.context_menu.show(
                    event,
                    path=f.path,
                    name=f.name,
                    size=f.size,
                    is_dir=False,
                )

    def _sort_by(self, col: str) -> None:
        """Sort the file list by clicked column."""
        if self._sort_col == col:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_col = col
            self._sort_reverse = (col in ("size", "rank"))

        if col == "rank":
            pass # already ordered by initial rank or size
        elif col == "size":
            self._files.sort(key=lambda x: x.size, reverse=self._sort_reverse)
        elif col == "name":
            self._files.sort(key=lambda x: x.name.lower(), reverse=self._sort_reverse)
        elif col == "ext":
            self._files.sort(key=lambda x: x.extension.lower(), reverse=self._sort_reverse)
        elif col == "path":
            self._files.sort(key=lambda x: x.path.lower(), reverse=self._sort_reverse)

        self._refresh_table()

    def clear(self) -> None:
        """Clear all rows and state."""
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._files.clear()
        self._iid_to_file.clear()
        self._path_to_iid.clear()
