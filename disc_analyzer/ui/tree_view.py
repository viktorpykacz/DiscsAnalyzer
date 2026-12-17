"""
Hierarchical Directory Treeview component.
Displays directory structure sorted descending by size, % of parent with ASCII/Unicode
progress bar, items count, and full path. Supports lazy-loading, sorting, right-click
context menu, and dynamic updates upon safe deletion.
"""

from __future__ import annotations
import os
import tkinter as tk
import tkinter.messagebox
import tkinter.ttk as ttk
from typing import Optional, Callable, Dict, List
import customtkinter as ctk

from ..models import FSNode
from ..utils import format_size, format_percentage_bar, get_file_icon, open_in_explorer
from ..theme import (
    COLOR_CARD_DARK,
    COLOR_BG_DARK,
    COLOR_TEXT_PRIMARY,
    COLOR_TEXT_SECONDARY,
    COLOR_ACCENT_BLUE,
    COLOR_ACCENT_RED,
)
from .context_menu import ActionContextMenu


class DirectoryTreeView(ctk.CTkFrame):
    """
    Directory Tree widget using styled ttk.Treeview with lazy loading and
    dynamic size updating upon safe deletion.
    """

    def __init__(
        self,
        master,
        on_item_deleted: Optional[Callable[[str, int, bool], None]] = None,
        on_rescan_folder: Optional[Callable[[str], None]] = None,
        **kwargs,
    ):
        super().__init__(master, fg_color=COLOR_CARD_DARK, corner_radius=6, **kwargs)
        self.on_item_deleted_callback = on_item_deleted
        self.on_rescan_folder_callback = on_rescan_folder

        self._root_node: Optional[FSNode] = None
        self._iid_to_node: Dict[str, FSNode] = {}
        self._path_to_node: Dict[str, FSNode] = {}
        self._counter: int = 0
        self._sort_col: str = "size"
        self._sort_reverse: bool = True

        self._init_ui()

    def _init_ui(self) -> None:
        # Header / toolbar
        toolbar = ctk.CTkFrame(self, fg_color="transparent", height=32)
        toolbar.pack(fill="x", padx=10, pady=(8, 4))

        title_lbl = ctk.CTkLabel(
            toolbar,
            text="📁 Directory Structure (Sorted by Size)",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=COLOR_TEXT_PRIMARY,
        )
        title_lbl.pack(side="left")

        # Action buttons in toolbar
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

        self.btn_collapse = ctk.CTkButton(
            toolbar,
            text="➖ Collapse All",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color="#34495e",
            hover_color="#2c3e50",
            width=100,
            height=28,
            command=self.collapse_all,
        )
        self.btn_collapse.pack(side="right", padx=(4, 4))

        # Container for Treeview and scrollbars
        tree_container = tk.Frame(self, bg=COLOR_CARD_DARK)
        tree_container.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        columns = ("size", "percent", "items", "path")
        self.tree = ttk.Treeview(
            tree_container,
            columns=columns,
            selectmode="browse",
            style="Treeview",
        )

        # Configure columns
        self.tree.heading("#0", text="Name", anchor="w", command=lambda: self._sort_column("name"))
        self.tree.heading("size", text="Size", anchor="e", command=lambda: self._sort_column("size"))
        self.tree.heading("percent", text="% of Parent", anchor="w", command=lambda: self._sort_column("percent"))
        self.tree.heading("items", text="Items Count", anchor="e", command=lambda: self._sort_column("items"))
        self.tree.heading("path", text="Full Path", anchor="w")

        self.tree.column("#0", width=280, minwidth=180, stretch=True)
        self.tree.column("size", width=110, minwidth=85, anchor="e", stretch=False)
        self.tree.column("percent", width=160, minwidth=130, anchor="w", stretch=False)
        self.tree.column("items", width=100, minwidth=80, anchor="e", stretch=False)
        self.tree.column("path", width=350, minwidth=200, stretch=True)

        # Scrollbars
        vsb = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview, style="Vertical.TScrollbar")
        hsb = ttk.Scrollbar(tree_container, orient="horizontal", command=self.tree.xview, style="Horizontal.TScrollbar")
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        tree_container.grid_rowconfigure(0, weight=1)
        tree_container.grid_columnconfigure(0, weight=1)

        # Bind events
        self.tree.bind("<<TreeviewOpen>>", self._on_treeview_open)
        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<Button-3>", self._on_right_click)

        # Context Menu
        self.context_menu = ActionContextMenu(
            self.tree,
            on_delete_callback=self._handle_context_delete,
            on_rescan_callback=self.on_rescan_folder_callback,
        )

    def populate(self, root_node: FSNode) -> None:
        """
        Populate the treeview with the scanned root node and its immediate children.
        Subfolders are lazily loaded on expansion.
        """
        self.clear()
        self._root_node = root_node
        if root_node is None:
            return

        # Insert Root Node
        root_iid = self._alloc_iid(root_node)
        icon = get_file_icon(root_node.name, root_node.is_dir)
        self.tree.insert(
            "",
            "end",
            iid=root_iid,
            text=f" {icon} {root_node.name}",
            values=(
                format_size(root_node.size),
                format_percentage_bar(100.0),
                f"{root_node.items_count:,}",
                root_node.path,
            ),
            open=True,
        )
        root_node.is_loaded_in_tree = True

        # Insert Root's direct children
        self._insert_children(root_iid, root_node)

    def _insert_children(self, parent_iid: str, parent_node: FSNode) -> None:
        """Insert direct children of parent_node under parent_iid."""
        # Sort this level by the current column (deeper levels are sorted when expanded)
        parent_node.sort_children(by=self._sort_col, reverse=self._sort_reverse, recursive=False)

        for child in parent_node.children:
            child_iid = self._alloc_iid(child)
            icon = get_file_icon(child.name, child.is_dir)
            pct = child.get_parent_percentage()
            pct_bar = format_percentage_bar(pct)
            items_str = f"{child.items_count:,}" if child.is_dir else "-"

            self.tree.insert(
                parent_iid,
                "end",
                iid=child_iid,
                text=f" {icon} {child.name}",
                values=(
                    format_size(child.size),
                    pct_bar,
                    items_str,
                    child.path,
                ),
            )

            # If directory has sub-items, add a dummy child to enable the '+' expander
            if child.is_dir and len(child.children) > 0:
                dummy_iid = f"__dummy_{child_iid}__"
                self.tree.insert(child_iid, "end", iid=dummy_iid, text=" Loading...")
                child.is_loaded_in_tree = False
            else:
                child.is_loaded_in_tree = True

    def _on_treeview_open(self, event) -> None:
        """Handles lazy-loading when an item is expanded."""
        selected_iids = self.tree.selection()
        # Find which item is opened
        focus_iid = self.tree.focus()
        if not focus_iid or focus_iid not in self._iid_to_node:
            return

        node = self._iid_to_node[focus_iid]
        if not node.is_dir:
            return

        children = self.tree.get_children(focus_iid)
        # Check if first child is dummy
        if children and children[0].startswith("__dummy_"):
            # Remove dummy
            self.tree.delete(children[0])
            # Insert real children
            self._insert_children(focus_iid, node)
            node.is_loaded_in_tree = True

    def _on_double_click(self, event) -> None:
        """Double clicking a file opens it in Explorer."""
        node = self.get_selected_node()
        if node and not node.is_dir:
            open_in_explorer(node.path)

    def _on_right_click(self, event) -> None:
        """Right click selects the clicked item and opens context menu."""
        row_iid = self.tree.identify_row(event.y)
        if row_iid:
            self.tree.selection_set(row_iid)
            node = self._iid_to_node.get(row_iid)
            if node:
                self.context_menu.show(
                    event,
                    path=node.path,
                    name=node.name,
                    size=node.size,
                    is_dir=node.is_dir,
                )

    def get_selected_node(self) -> Optional[FSNode]:
        """Return the currently selected FSNode or None."""
        selected = self.tree.selection()
        if not selected:
            return None
        return self._iid_to_node.get(selected[0])

    def open_selected_in_explorer(self) -> None:
        """Open the currently selected item in File Explorer."""
        node = self.get_selected_node()
        if node:
            try:
                open_in_explorer(node.path)
            except Exception as e:
                tk.messagebox.showerror("Error", f"Could not open path:\n{e}", parent=self)

    def delete_selected(self) -> None:
        """Safely delete selected item with confirmation dialog."""
        node = self.get_selected_node()
        if not node:
            tk.messagebox.showinfo("Select Item", "Please select a file or folder to delete.", parent=self)
            return

        item_type = "folder and all its contents" if node.is_dir else "file"
        confirmed = tk.messagebox.askyesno(
            "Confirm Safe Deletion",
            f"Are you sure you want to move this {item_type} to the Windows Recycle Bin?\n\n"
            f"Name: {node.name}\n"
            f"Size: {format_size(node.size)}\n"
            f"Path: {node.path}\n\n"
            "This item can be restored from the Recycle Bin if needed.",
            icon="warning",
            parent=self,
        )

        if not confirmed:
            return

        from ..utils import move_to_recycle_bin
        try:
            move_to_recycle_bin(node.path)
        except Exception as err:
            tk.messagebox.showerror(
                "Deletion Error",
                f"Failed to move item to Recycle Bin:\n{err}",
                parent=self,
            )
            return

        self._handle_context_delete(node.path)

    def _handle_context_delete(self, deleted_path: str) -> None:
        """Called after this view deleted an item: update the tree and notify the window."""
        self.remove_path(deleted_path, notify=True)

    def remove_path(self, deleted_path: str, notify: bool = True) -> None:
        """
        Dynamically updates the tree structure after safe deletion:
        - Removes the deleted node from parent (also when it was never rendered)
        - Subtracts deleted size and item count up the tree to the root
        - Updates displayed size, % of parent, and item count for parent & ancestors
        - Recalculates % of parent for siblings
        - Calls the global callback when notify is True
        """
        deleted_path = os.path.normpath(deleted_path)
        node = self._path_to_node.get(deleted_path)
        if node is None and self._root_node is not None:
            # Node lives in a folder that was never expanded, so it has no row yet
            node = self._root_node.find_node(deleted_path)
        if node is None:
            return

        parent = node.parent
        deleted_size = node.size
        deleted_count = (node.items_count + 1) if node.is_dir else 1
        is_dir = node.is_dir

        # 1. Remove node from parent data model
        if parent:
            parent.remove_child(node)
            parent.propagate_delta(-deleted_size, -deleted_count)

        # 2. Remove node (and its rendered descendants) from Treeview and lookup maps
        node_iid = getattr(node, "tree_iid", None)
        if node_iid and self.tree.exists(node_iid):
            self.tree.delete(node_iid)
        self._forget_subtree(node)

        # 3. Update parent & ancestors in Treeview
        curr = parent
        while curr is not None:
            if hasattr(curr, "tree_iid") and curr.tree_iid and self.tree.exists(curr.tree_iid):
                pct = curr.get_parent_percentage()
                pct_str = format_percentage_bar(pct)
                items_str = f"{curr.items_count:,}" if curr.is_dir else "-"
                self.tree.item(
                    curr.tree_iid,
                    values=(format_size(curr.size), pct_str, items_str, curr.path),
                )
            curr = curr.parent

        # 4. Update siblings' % of parent
        if parent:
            for sibling in parent.children:
                if hasattr(sibling, "tree_iid") and sibling.tree_iid and self.tree.exists(sibling.tree_iid):
                    pct = sibling.get_parent_percentage()
                    pct_str = format_percentage_bar(pct)
                    items_str = f"{sibling.items_count:,}" if sibling.is_dir else "-"
                    self.tree.item(
                        sibling.tree_iid,
                        values=(format_size(sibling.size), pct_str, items_str, sibling.path),
                    )

        # 5. Notify outer application
        if notify and self.on_item_deleted_callback:
            self.on_item_deleted_callback(deleted_path, deleted_size, is_dir)

    def _forget_subtree(self, node: FSNode) -> None:
        """Drop a removed node and its rendered descendants from the lookup maps."""
        stack = [node]
        while stack:
            curr = stack.pop()
            iid = getattr(curr, "tree_iid", None)
            if iid is not None:
                if self._iid_to_node.get(iid) is curr:
                    del self._iid_to_node[iid]
                curr.tree_iid = None
            if self._path_to_node.get(curr.path) is curr:
                del self._path_to_node[curr.path]
            if curr.is_dir and curr.is_loaded_in_tree:
                stack.extend(curr.children)

    def collapse_all(self) -> None:
        """Collapse all expanded nodes in the tree."""
        for item in self.tree.get_children():
            self._collapse_recursive(item)

    def _collapse_recursive(self, item_iid: str) -> None:
        self.tree.item(item_iid, open=False)
        for child in self.tree.get_children(item_iid):
            self._collapse_recursive(child)

    def _sort_column(self, col: str) -> None:
        """Toggle column sort order and refresh visible nodes."""
        if self._sort_col == col:
            self._sort_reverse = not self._sort_reverse
        else:
            self._sort_col = col
            self._sort_reverse = True

        if self._root_node:
            # populate() re-sorts each level lazily via _insert_children
            self.populate(self._root_node)

    def _alloc_iid(self, node: FSNode) -> str:
        """Generate a clean, collision-free iid for a node."""
        self._counter += 1
        iid = f"n_{self._counter}"
        node.tree_iid = iid
        self._iid_to_node[iid] = node
        self._path_to_node[node.path] = node
        return iid

    def clear(self) -> None:
        """Clear all items and mappings."""
        for item in self.tree.get_children():
            self.tree.delete(item)
        # Stale iids on nodes would point at rows reused after the next populate()
        for node in self._iid_to_node.values():
            node.tree_iid = None
        self._iid_to_node.clear()
        self._path_to_node.clear()
        self._counter = 0
        self._root_node = None
