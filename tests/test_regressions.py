"""
Regression tests for bugs found in the 2026-12-17 review:
deletion sync between views, tree column sorting, NTFS junctions in the scanner.
"""

import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

from disc_analyzer.models import ScanResult
from disc_analyzer.scanner import DiskScanner
from disc_analyzer.ui.main_window import MainWindow


def scan(path: str) -> ScanResult:
    q = queue.Queue()
    DiskScanner(path, q, threading.Event()).start().join()
    return [m for m in list(q.queue) if isinstance(m, ScanResult)][0]


def write(path: str, size: int) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"x" * size)


class TestDeletionSync(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.small = os.path.join(self.dir, "small.bin")
        self.deep = os.path.join(self.dir, "a", "deep", "big.bin")
        write(self.small, 1000)
        write(self.deep, 5000)
        self.result = scan(self.dir)
        self.app = MainWindow()
        self.app.withdraw()
        self.app._handle_scan_result(self.result)

    def tearDown(self):
        self.app.destroy()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_tree_delete_of_top_file_subtracts_size_once(self):
        self.app.tree_view._handle_context_delete(self.small)
        self.assertEqual(self.app._total_size, 5000)
        self.assertNotIn(self.small, [f.path for f in self.app.top_files_view._files])

    def test_top_delete_subtracts_size_once(self):
        self.app.top_files_view._handle_context_delete(self.small)
        self.assertEqual(self.app._total_size, 5000)
        self.assertEqual(self.result.root_node.size, 5000)

    def test_top_delete_of_file_in_unexpanded_folder_updates_tree_model(self):
        self.app.top_files_view._handle_context_delete(self.deep)
        root = self.result.root_node
        self.assertEqual(root.size, 1000)
        self.assertIsNone(root.find_node(self.deep))
        self.assertEqual(self.app._total_size, 1000)

    def test_tree_folder_delete_removes_its_files_from_top_list(self):
        self.app.tree_view._handle_context_delete(os.path.join(self.dir, "a"))
        self.assertEqual([f.path for f in self.app.top_files_view._files], [self.small])
        self.assertEqual(self.app._total_size, 1000)


class TestTreeSorting(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        write(os.path.join(self.dir, "b_big.bin"), 3000)
        write(os.path.join(self.dir, "a_small.bin"), 1000)
        write(os.path.join(self.dir, "c_mid.bin"), 2000)
        self.app = MainWindow()
        self.app.withdraw()
        self.app._handle_scan_result(scan(self.dir))

    def tearDown(self):
        self.app.destroy()
        shutil.rmtree(self.dir, ignore_errors=True)

    def displayed_names(self):
        tree = self.app.tree_view.tree
        root_iid = tree.get_children()[0]
        return [self.app.tree_view._iid_to_node[i].name for i in tree.get_children(root_iid)]

    def test_name_sort_is_visible(self):
        self.app.tree_view._sort_column("name")
        self.assertEqual(self.displayed_names(), ["a_small.bin", "b_big.bin", "c_mid.bin"])

    def test_size_sort_toggles_to_ascending(self):
        self.app.tree_view._sort_column("size")
        self.assertEqual(self.displayed_names(), ["a_small.bin", "c_mid.bin", "b_big.bin"])

    def test_percent_sort_toggles_order(self):
        self.app.tree_view._sort_column("percent")
        self.assertEqual(self.displayed_names(), ["b_big.bin", "c_mid.bin", "a_small.bin"])
        self.app.tree_view._sort_column("percent")
        self.assertEqual(self.displayed_names(), ["a_small.bin", "c_mid.bin", "b_big.bin"])


@unittest.skipUnless(sys.platform == "win32", "NTFS junctions are Windows-only")
class TestJunctions(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        write(os.path.join(self.dir, "real", "data.bin"), 4000)
        self.link = os.path.join(self.dir, "real", "loop")
        subprocess.run(["cmd", "/c", "mklink", "/J", self.link, self.dir],
                       check=True, capture_output=True)

    def tearDown(self):
        subprocess.run(["cmd", "/c", "rmdir", self.link], capture_output=True)
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_scanner_does_not_follow_junctions(self):
        result = scan(self.dir)
        self.assertIsNone(result.error_message)
        self.assertEqual(result.total_size, 4000)
        self.assertEqual(result.total_files, 1)


if __name__ == "__main__":
    unittest.main()
