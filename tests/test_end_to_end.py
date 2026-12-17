"""
End-to-end test simulating a full scan and safe deletion in MainWindow.
"""

import os
import time
import tempfile
import unittest
from disc_analyzer.ui.main_window import MainWindow
from disc_analyzer.utils import move_to_recycle_bin


class TestEndToEnd(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        sub = os.path.join(self.temp_dir, "test_dir")
        os.makedirs(sub)
        self.file_path = os.path.join(sub, "large_video.mp4")
        with open(self.file_path, "wb") as f:
            f.write(b"0" * 40000)

        self.app = MainWindow()
        self.app.withdraw()

    def tearDown(self):
        import shutil
        if hasattr(self, "app"):
            self.app.destroy()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_full_scan_and_tree_population(self):
        self.app.start_scan(self.temp_dir)

        # Process events until scan finishes
        start = time.time()
        while self.app._is_scanning and time.time() - start < 5.0:
            self.app.update()
            time.sleep(0.05)

        self.assertFalse(self.app._is_scanning)
        self.assertEqual(self.app._total_files, 1)
        self.assertEqual(self.app._total_dirs, 1)
        self.assertEqual(self.app._total_size, 40000)
        self.assertEqual(len(self.app.top_files_view._files), 1)
        self.assertEqual(self.app.top_files_view._files[0].name, "large_video.mp4")

        # Test dynamic deletion synchronization
        # Simulate deletion of the file
        self.app._on_tree_item_deleted(self.file_path, 40000, is_dir=False)
        self.assertEqual(self.app._total_size, 0)
        self.assertEqual(len(self.app.top_files_view._files), 0)


if __name__ == "__main__":
    unittest.main()
