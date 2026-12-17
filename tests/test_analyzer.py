"""
Automated unit and integration tests for DiscsAnalyzer.
"""

import os
import tempfile
import queue
import threading
import unittest

from disc_analyzer.models import FSNode, FileInfo, DriveInfo, ScanProgress, ScanResult
from disc_analyzer.utils import (
    format_size,
    format_percentage_bar,
    truncate_path,
    format_time,
    get_file_icon,
    get_system_drives,
)
from disc_analyzer.scanner import DiskScanner


class TestModels(unittest.TestCase):
    def test_fsnode_hierarchy_and_delta_propagation(self):
        root = FSNode(name="root", path="C:\\root", is_dir=True)
        sub1 = FSNode(name="sub1", path="C:\\root\\sub1", is_dir=True, parent=root)
        file1 = FSNode(name="file1.txt", path="C:\\root\\sub1\\file1.txt", is_dir=False, size=1000, parent=sub1)
        file2 = FSNode(name="file2.txt", path="C:\\root\\sub1\\file2.txt", is_dir=False, size=2000, parent=sub1)

        sub1.add_child(file1)
        sub1.add_child(file2)
        sub1.size = 3000
        sub1.items_count = 2

        root.add_child(sub1)
        root.size = 3000
        root.items_count = 3

        # Percent calculation
        self.assertEqual(sub1.get_parent_percentage(), 100.0)
        self.assertAlmostEqual(file1.get_parent_percentage(), (1000 / 3000) * 100.0)

        # Delta propagation upon deletion of file2 (size 2000)
        sub1.remove_child(file2)
        sub1.propagate_delta(-2000, -1)

        self.assertEqual(sub1.size, 1000)
        self.assertEqual(root.size, 1000)
        self.assertEqual(sub1.items_count, 1)
        self.assertEqual(root.items_count, 2)

    def test_fsnode_sorting(self):
        parent = FSNode(name="parent", path="C:\\parent", is_dir=True)
        f_small = FSNode(name="small", path="C:\\parent\\small", is_dir=False, size=100)
        f_large = FSNode(name="large", path="C:\\parent\\large", is_dir=False, size=5000)
        f_mid = FSNode(name="mid", path="C:\\parent\\mid", is_dir=False, size=2000)

        parent.add_child(f_small)
        parent.add_child(f_large)
        parent.add_child(f_mid)

        parent.sort_children(by="size", reverse=True)
        self.assertEqual(parent.children[0].name, "large")
        self.assertEqual(parent.children[1].name, "mid")
        self.assertEqual(parent.children[2].name, "small")


class TestUtils(unittest.TestCase):
    def test_format_size(self):
        self.assertEqual(format_size(0), "0 B")
        self.assertEqual(format_size(512), "512 B")
        self.assertEqual(format_size(1024), "1.00 KB")
        self.assertEqual(format_size(1024 * 1024), "1.00 MB")
        self.assertEqual(format_size(1024 * 1024 * 1024 * 2), "2.00 GB")

    def test_format_percentage_bar(self):
        bar_50 = format_percentage_bar(50.0, bar_length=8)
        self.assertIn("████░░░░", bar_50)
        self.assertIn("50.0%", bar_50)

        bar_100 = format_percentage_bar(100.0, bar_length=8)
        self.assertIn("████████", bar_100)
        self.assertIn("100.0%", bar_100)

    def test_truncate_path(self):
        short = "C:\\test\\file.txt"
        self.assertEqual(truncate_path(short, 50), short)

        long_p = "C:\\very\\long\\path\\nested\\deeply\\into\\the\\filesystem\\my_large_archive.zip"
        trunc = truncate_path(long_p, 30)
        self.assertIn("...", trunc)
        self.assertLessEqual(len(trunc), 32)

    def test_get_file_icon(self):
        self.assertEqual(get_file_icon("folder", is_dir=True), "📁")
        self.assertEqual(get_file_icon("movie.mp4", is_dir=False), "🎬")
        self.assertEqual(get_file_icon("song.mp3", is_dir=False), "🎵")
        self.assertEqual(get_file_icon("archive.zip", is_dir=False), "📦")
        self.assertEqual(get_file_icon("photo.png", is_dir=False), "🖼️")
        self.assertEqual(get_file_icon("script.py", is_dir=False), "📝")

    def test_get_system_drives(self):
        drives = get_system_drives()
        self.assertGreaterEqual(len(drives), 1)
        self.assertTrue(any(d.mountpoint.startswith("C:") for d in drives))


class TestScanner(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        # Create test directory tree with known sizes
        sub = os.path.join(self.temp_dir, "subfolder")
        os.makedirs(sub)

        with open(os.path.join(self.temp_dir, "file_10k.bin"), "wb") as f:
            f.write(b"0" * 10000)

        with open(os.path.join(sub, "file_50k.bin"), "wb") as f:
            f.write(b"1" * 50000)

        with open(os.path.join(sub, "file_5k.bin"), "wb") as f:
            f.write(b"2" * 5000)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_scanner_execution(self):
        q = queue.Queue()
        cancel_ev = threading.Event()
        scanner = DiskScanner(self.temp_dir, q, cancel_ev)
        t = scanner.start()
        t.join()

        result = None
        while not q.empty():
            msg = q.get()
            if isinstance(msg, ScanResult):
                result = msg

        self.assertIsNotNone(result)
        self.assertFalse(result.cancelled)
        self.assertEqual(result.total_files, 3)
        self.assertEqual(result.total_dirs, 1)
        self.assertEqual(result.total_size, 65000)

        # Verify top files
        self.assertEqual(len(result.top_files), 3)
        self.assertEqual(result.top_files[0].name, "file_50k.bin")
        self.assertEqual(result.top_files[0].size, 50000)
        self.assertEqual(result.top_files[1].name, "file_10k.bin")
        self.assertEqual(result.top_files[2].name, "file_5k.bin")


if __name__ == "__main__":
    unittest.main()
