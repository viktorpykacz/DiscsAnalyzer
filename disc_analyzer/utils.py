"""
Utility functions for DiscsAnalyzer.
Includes human-readable formatting, disk partition detection,
path truncation, file type icons, and Windows Explorer interaction.
"""

from __future__ import annotations
import os
import sys
import ctypes
import subprocess
from typing import List, Optional
import psutil
from send2trash import send2trash

from .models import DriveInfo


def format_size(size_bytes: int) -> str:
    """Format bytes into human-readable string (B, KB, MB, GB, TB, PB)."""
    if size_bytes < 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    value = float(size_bytes)
    unit_idx = 0
    while value >= 1024.0 and unit_idx < len(units) - 1:
        value /= 1024.0
        unit_idx += 1

    if unit_idx == 0:
        return f"{int(value)} B"
    elif value < 10.0:
        return f"{value:.2f} {units[unit_idx]}"
    elif value < 100.0:
        return f"{value:.1f} {units[unit_idx]}"
    else:
        return f"{value:.1f} {units[unit_idx]}"


def format_percentage_bar(percentage: float, bar_length: int = 8) -> str:
    """
    Renders an ASCII/Unicode progress bar string.
    Example: '████░░░░  50.0%'
    """
    pct = max(0.0, min(100.0, percentage))
    filled_chars = int(round((bar_length * pct) / 100.0))
    bar = "█" * filled_chars + "░" * (bar_length - filled_chars)
    return f"{bar} {pct:5.1f}%"


def truncate_path(path: str, max_chars: int = 55) -> str:
    """
    Truncate path with ellipsis in the middle or prefix if longer than max_chars.
    Example: 'C:\\Users\\...\\Documents\\file.txt'
    """
    if not path or len(path) <= max_chars:
        return path
    
    # Try middle truncation
    half = (max_chars - 5) // 2
    return f"{path[:half]}...{path[-half:]}"


def format_time(seconds: float) -> str:
    """Format seconds into MM:SS or HH:MM:SS string."""
    total_sec = int(seconds)
    hours = total_sec // 3600
    minutes = (total_sec % 3600) // 60
    secs = total_sec % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def get_file_icon(name: str, is_dir: bool) -> str:
    """Return an appropriate emoji/symbol icon based on item type and extension."""
    if is_dir:
        return "📁"

    _, ext = os.path.splitext(name)
    ext = ext.lower()

    video_exts = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".ts"}
    audio_exts = {".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a"}
    image_exts = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".ico", ".tiff", ".raw", ".psd"}
    archive_exts = {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso", ".img", ".vhd", ".vhdx"}
    doc_exts = {".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".txt", ".md", ".rtf", ".csv"}
    code_exts = {".py", ".js", ".ts", ".html", ".css", ".json", ".xml", ".cpp", ".c", ".h", ".cs", ".java", ".rs", ".go"}
    exec_exts = {".exe", ".msi", ".dll", ".sys", ".bat", ".cmd", ".ps1", ".vbs"}

    if ext in video_exts:
        return "🎬"
    elif ext in audio_exts:
        return "🎵"
    elif ext in image_exts:
        return "🖼️"
    elif ext in archive_exts:
        return "📦"
    elif ext in doc_exts:
        return "📄"
    elif ext in code_exts:
        return "📝"
    elif ext in exec_exts:
        return "⚙️"
    return "📄"


def get_windows_volume_label(mountpoint: str) -> str:
    """Query Windows volume label using Win32 API if available."""
    if sys.platform != "win32":
        return ""
    try:
        vol_buf = ctypes.create_unicode_buffer(1024)
        fs_buf = ctypes.create_unicode_buffer(1024)
        mp = mountpoint if mountpoint.endswith("\\") else mountpoint + "\\"
        ret = ctypes.windll.kernel32.GetVolumeInformationW(
            mp, vol_buf, 1024, None, None, None, fs_buf, 1024
        )
        if ret:
            return vol_buf.value
    except Exception:
        pass
    return ""


def get_system_drives() -> List[DriveInfo]:
    """
    Detect all connected drives (local, removable, external)
    and calculate their total, used, and free space.
    """
    drives: List[DriveInfo] = []
    try:
        partitions = psutil.disk_partitions(all=False)
    except Exception:
        partitions = []

    for part in partitions:
        mp = part.mountpoint
        try:
            usage = psutil.disk_usage(mp)
            label = get_windows_volume_label(mp)
            if not label:
                label = "Local Disk" if "fixed" in part.opts.lower() else "Drive"

            drives.append(
                DriveInfo(
                    device=part.device,
                    mountpoint=mp,
                    fstype=part.fstype,
                    label=label,
                    total_bytes=usage.total,
                    used_bytes=usage.used,
                    free_bytes=usage.free,
                    percent_used=usage.percent,
                )
            )
        except (PermissionError, OSError):
            # Drive may be an empty CD-ROM, unmounted USB, or inaccessible
            continue

    return drives


def open_in_explorer(target_path: str) -> None:
    """
    Open the given path in Windows File Explorer.
    If it's a file, highlight/select the file.
    If it's a directory, open the directory.
    """
    norm_path = os.path.abspath(os.path.normpath(target_path))
    if not os.path.exists(norm_path):
        raise FileNotFoundError(f"Path does not exist: {norm_path}")

    if sys.platform == "win32":
        if os.path.isfile(norm_path):
            # explorer /select,<path> selects the file in Explorer
            subprocess.Popen(["explorer", f"/select,{norm_path}"])
        else:
            os.startfile(norm_path)
    else:
        # Cross-platform fallback
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-R" if os.path.isfile(norm_path) else "", norm_path])
        else:
            subprocess.Popen(["xdg-open", norm_path if os.path.isdir(norm_path) else os.path.dirname(norm_path)])


def move_to_recycle_bin(target_path: str) -> None:
    """
    Safely move the file or directory to Windows Recycle Bin.
    Raises OSError if deletion fails.
    """
    norm_path = os.path.abspath(os.path.normpath(target_path))
    if not os.path.exists(norm_path):
        raise FileNotFoundError(f"Path does not exist: {norm_path}")
    send2trash(norm_path)
