"""
Data models for DiscsAnalyzer.
Represents filesystem nodes, drives, file information, and scan statistics.
"""

from __future__ import annotations
import os
from dataclasses import dataclass, field
from typing import Optional, List, Dict


@dataclass
class FileInfo:
    """Represents a single file, particularly used for the Top 100 Largest Files."""
    path: str
    name: str
    size: int
    extension: str
    is_dir: bool = False
    parent_path: str = ""

    def __post_init__(self):
        if not self.extension and not self.is_dir:
            _, ext = os.path.splitext(self.name)
            self.extension = ext.lower()
        if not self.parent_path:
            self.parent_path = os.path.dirname(self.path)


class FSNode:
    """
    Hierarchical filesystem node (file or directory).
    Allows calculating cumulative sizes, maintaining child hierarchy,
    and dynamically propagating size updates upon deletion.
    """

    def __init__(
        self,
        name: str,
        path: str,
        is_dir: bool,
        size: int = 0,
        parent: Optional[FSNode] = None,
    ):
        self.name: str = name
        self.path: str = os.path.normpath(path)
        self.is_dir: bool = is_dir
        self.size: int = size
        self.parent: Optional[FSNode] = parent
        self.children: List[FSNode] = []
        self._children_by_path: Dict[str, FSNode] = {}
        self.items_count: int = 0  # Total recursive count of items (files + subdirectories)
        self.file_count: int = 0
        self.dir_count: int = 0
        self.is_loaded_in_tree: bool = False

    def add_child(self, child: FSNode) -> None:
        """Add a child node to this directory node."""
        self.children.append(child)
        self._children_by_path[child.path] = child
        child.parent = self

    def remove_child(self, child: FSNode) -> bool:
        """Remove a child node from this directory."""
        if child in self.children:
            self.children.remove(child)
            self._children_by_path.pop(child.path, None)
            child.parent = None
            return True
        return False

    def find_node(self, target_path: str) -> Optional[FSNode]:
        """Find a node anywhere in the subtree by normalized absolute path."""
        norm_target = os.path.normpath(target_path)
        if self.path == norm_target:
            return self

        # Check direct children first for fast lookup
        if norm_target in self._children_by_path:
            return self._children_by_path[norm_target]

        # Check subdirectories
        for child in self.children:
            if child.is_dir and (norm_target == child.path or norm_target.startswith(child.path + os.sep)):
                found = child.find_node(norm_target)
                if found is not None:
                    return found
        return None

    def sort_children(self, by: str = "size", reverse: bool = True, recursive: bool = True) -> None:
        """Sort children list (default: descending by size)."""
        # Siblings share one parent, so "% of parent" orders exactly like size
        if by in ("size", "percent"):
            self.children.sort(key=lambda c: c.size, reverse=reverse)
        elif by == "name":
            self.children.sort(key=lambda c: c.name.lower(), reverse=not reverse)
        elif by == "items":
            self.children.sort(key=lambda c: c.items_count, reverse=reverse)

        if recursive:
            for child in self.children:
                if child.is_dir:
                    child.sort_children(by=by, reverse=reverse, recursive=True)

    def propagate_delta(self, size_delta: int, count_delta: int) -> None:
        """
        Propagate size and item count changes up the ancestor hierarchy to root.
        Used when items are deleted.
        """
        curr: Optional[FSNode] = self
        while curr is not None:
            curr.size = max(0, curr.size + size_delta)
            curr.items_count = max(0, curr.items_count + count_delta)
            curr = curr.parent

    def get_parent_percentage(self) -> float:
        """Return percentage of parent's size (0.0 to 100.0)."""
        if self.parent is None or self.parent.size <= 0:
            return 100.0
        return min(100.0, max(0.0, (self.size / self.parent.size) * 100.0))

    def __repr__(self) -> str:
        type_str = "Dir" if self.is_dir else "File"
        return f"<FSNode {type_str} name='{self.name}' size={self.size} items={self.items_count}>"


@dataclass
class DriveInfo:
    """Information about a mounted partition / drive."""
    device: str
    mountpoint: str
    fstype: str
    label: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent_used: float

    @property
    def display_name(self) -> str:
        clean_mp = self.mountpoint.rstrip("\\/")
        lbl = f" ({self.label})" if self.label else ""
        fs = f" [{self.fstype}]" if self.fstype else ""
        return f"{clean_mp}{lbl}{fs}"


@dataclass
class ScanProgress:
    """Real-time progress data sent from scanner worker thread to UI."""
    current_path: str
    files_count: int
    dirs_count: int
    total_size: int
    elapsed_time: float


@dataclass
class ScanResult:
    """Final result emitted upon scan completion or cancellation."""
    root_node: Optional[FSNode]
    top_files: List[FileInfo]
    total_files: int
    total_dirs: int
    total_size: int
    elapsed_time: float
    cancelled: bool = False
    error_message: Optional[str] = None
