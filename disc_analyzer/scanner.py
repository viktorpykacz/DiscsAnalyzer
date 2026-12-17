"""
High-Performance Asynchronous Disk Scanner.
Recursively traverses directories using os.scandir, calculates folder sizes bottom-up,
tracks the Top 100 Largest Files with a min-heap, and delivers throttled progress updates
over a thread-safe queue.
"""

from __future__ import annotations
import os
import sys
import time
import heapq
import queue
import threading
from typing import List, Tuple, Optional

from .models import FSNode, FileInfo, ScanProgress, ScanResult

_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003


def _is_junction(entry: os.DirEntry) -> bool:
    """
    True for NTFS junctions (mount-point reparse points), which DirEntry.is_symlink()
    does not report. Other reparse points, e.g. OneDrive placeholders, are real folders.
    """
    if hasattr(entry, "is_junction"):  # Python 3.12+
        return entry.is_junction()
    if sys.platform != "win32":
        return False
    return getattr(os.lstat(entry.path), "st_reparse_tag", 0) == _IO_REPARSE_TAG_MOUNT_POINT


class DiskScanner:
    """
    Asynchronous disk scanner that runs on a background worker thread.
    Gracefully catches and ignores permission and filesystem errors,
    protects against symlink loops, and supports cancellation via threading.Event.
    """

    def __init__(
        self,
        target_path: str,
        update_queue: queue.Queue,
        cancel_event: threading.Event,
        progress_interval_sec: float = 0.08,
    ):
        norm_path = os.path.abspath(os.path.normpath(target_path))
        # Ensure drive roots like 'C:' end with a backslash 'C:\' on Windows
        if len(norm_path) == 2 and norm_path[1] == ":":
            norm_path += "\\"
        self.target_path = norm_path
        self.update_queue = update_queue
        self.cancel_event = cancel_event
        self.progress_interval_sec = progress_interval_sec

        self._files_count: int = 0
        self._dirs_count: int = 0
        self._total_size: int = 0
        self._start_time: float = 0.0
        self._last_progress_time: float = 0.0
        self._file_counter: int = 0
        # Min-heap storing: (size, counter, FileInfo)
        self._top_heap: List[Tuple[int, int, FileInfo]] = []
        self._worker_thread: Optional[threading.Thread] = None

    def start(self) -> threading.Thread:
        """Launch the scan on a daemon background worker thread."""
        self._worker_thread = threading.Thread(
            target=self._run,
            name="DiskScannerWorker",
            daemon=True,
        )
        self._worker_thread.start()
        return self._worker_thread

    def _run(self) -> None:
        """Worker thread main routine."""
        # Increase recursion limit safely for deep directory trees
        sys.setrecursionlimit(max(sys.getrecursionlimit(), 50000))

        self._start_time = time.time()
        self._last_progress_time = self._start_time
        self._files_count = 0
        self._dirs_count = 0
        self._total_size = 0
        self._file_counter = 0
        self._top_heap.clear()

        # Initial progress notification
        self.update_queue.put(
            ScanProgress(
                current_path=self.target_path,
                files_count=0,
                dirs_count=0,
                total_size=0,
                elapsed_time=0.0,
            )
        )

        root_node: Optional[FSNode] = None
        error_msg: Optional[str] = None

        try:
            if not os.path.exists(self.target_path):
                raise FileNotFoundError(f"Path does not exist: {self.target_path}")

            if os.path.isfile(self.target_path):
                # Target is an individual file
                try:
                    fsize = os.path.getsize(self.target_path)
                except (PermissionError, OSError):
                    fsize = 0
                root_node = FSNode(
                    name=os.path.basename(self.target_path),
                    path=self.target_path,
                    is_dir=False,
                    size=fsize,
                )
                self._record_file(root_node.name, root_node.path, fsize)
                self._files_count = 1
                self._total_size = fsize
            else:
                # Target is a directory
                root_node = self._scan_dir(self.target_path, parent=None)

        except Exception as ex:
            error_msg = str(ex)

        elapsed = time.time() - self._start_time
        cancelled = self.cancel_event.is_set()

        # Sort children descending by size across the scanned tree
        if root_node is not None:
            root_node.sort_children(by="size", reverse=True, recursive=True)

        # Extract top 100 files sorted descending by size
        sorted_top_entries = sorted(self._top_heap, key=lambda item: item[0], reverse=True)
        top_files = [item[2] for item in sorted_top_entries]

        # Deliver final result
        result = ScanResult(
            root_node=root_node,
            top_files=top_files,
            total_files=self._files_count,
            total_dirs=self._dirs_count,
            total_size=self._total_size,
            elapsed_time=elapsed,
            cancelled=cancelled,
            error_message=error_msg,
        )
        self.update_queue.put(result)

    def _scan_dir(self, dir_path: str, parent: Optional[FSNode] = None) -> FSNode:
        """
        Recursively scan a directory using os.scandir.
        Accumulates sizes bottom-up.
        """
        # Determine display name (e.g., drive name like 'C:\' or folder name)
        name = os.path.basename(dir_path) or dir_path
        node = FSNode(name=name, path=dir_path, is_dir=True, parent=parent)

        if self.cancel_event.is_set():
            return node

        try:
            with os.scandir(dir_path) as it:
                entries = list(it)
        except (PermissionError, FileNotFoundError, OSError):
            return node

        folder_size = 0
        folder_items = 0
        file_count = 0
        dir_count = 0

        for entry in entries:
            if self.cancel_event.is_set():
                break

            try:
                # Skip symlinks and NTFS junctions: following them double-counts data
                # and junction loops recurse until paths get too long
                is_link = False
                try:
                    is_link = entry.is_symlink() or _is_junction(entry)
                except (PermissionError, OSError):
                    pass

                is_dir = False
                is_file = False
                try:
                    is_dir = entry.is_dir(follow_symlinks=False)
                    is_file = not is_dir and entry.is_file(follow_symlinks=False)
                except (PermissionError, OSError):
                    continue

                if is_dir and not is_link:
                    self._dirs_count += 1
                    dir_count += 1
                    child_node = self._scan_dir(entry.path, parent=node)
                    node.add_child(child_node)
                    folder_size += child_node.size
                    folder_items += child_node.items_count + 1
                    file_count += child_node.file_count
                    dir_count += child_node.dir_count

                elif is_file:
                    try:
                        st = entry.stat(follow_symlinks=False)
                        fsize = st.st_size
                    except (PermissionError, FileNotFoundError, OSError):
                        fsize = 0

                    self._files_count += 1
                    self._total_size += fsize
                    folder_size += fsize
                    folder_items += 1
                    file_count += 1

                    child_file = FSNode(
                        name=entry.name,
                        path=entry.path,
                        is_dir=False,
                        size=fsize,
                        parent=node,
                    )
                    node.add_child(child_file)
                    self._record_file(entry.name, entry.path, fsize)

            except (PermissionError, FileNotFoundError, OSError):
                continue

            self._notify_progress_throttled(entry.path)

        node.size = folder_size
        node.items_count = folder_items
        node.file_count = file_count
        node.dir_count = dir_count
        return node

    def _record_file(self, name: str, path: str, size: int) -> None:
        """Maintain top 100 largest files using a min-heap."""
        if size <= 0:
            return
        self._file_counter += 1
        file_info = FileInfo(name=name, path=path, size=size, extension="")
        if len(self._top_heap) < 100:
            heapq.heappush(self._top_heap, (size, self._file_counter, file_info))
        elif size > self._top_heap[0][0]:
            heapq.heapreplace(self._top_heap, (size, self._file_counter, file_info))

    def _notify_progress_throttled(self, current_path: str) -> None:
        """Emit progress update if interval has elapsed."""
        now = time.time()
        if now - self._last_progress_time >= self.progress_interval_sec:
            self._last_progress_time = now
            self.update_queue.put(
                ScanProgress(
                    current_path=current_path,
                    files_count=self._files_count,
                    dirs_count=self._dirs_count,
                    total_size=self._total_size,
                    elapsed_time=now - self._start_time,
                )
            )
