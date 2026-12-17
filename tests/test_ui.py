"""
UI Integration tests for MainWindow and components in headless / test mode.
"""

import unittest
from disc_analyzer.ui.main_window import MainWindow
from disc_analyzer.models import FSNode, FileInfo


class TestUIIntegration(unittest.TestCase):
    def setUp(self):
        self.app = MainWindow()
        self.app.withdraw() # Keep hidden during automated test

    def tearDown(self):
        self.app.destroy()

    def test_window_initialization(self):
        self.app.update()
        self.assertIsNotNone(self.app.drive_selector)
        self.assertIsNotNone(self.app.tree_view)
        self.assertIsNotNone(self.app.top_files_view)

    def test_view_mode_switching(self):
        self.app.update()

        # Switch to Directory Tree
        self.app._on_view_mode_changed("📁 Directory Tree")
        self.app.update()
        self.assertEqual(len(self.app.paned_window.panes()), 1)

        # Switch to Top 100 Files
        self.app._on_view_mode_changed("🔥 Top 100 Files")
        self.app.update()
        self.assertEqual(len(self.app.paned_window.panes()), 1)

        # Switch back to Split View
        self.app._on_view_mode_changed("◫ Split View")
        self.app.update()
        self.assertEqual(len(self.app.paned_window.panes()), 2)

    def test_tree_and_top_files_population(self):
        root = FSNode(name="test_root", path="C:\\test_root", is_dir=True, size=5000)
        file1 = FSNode(name="file1.mp4", path="C:\\test_root\\file1.mp4", is_dir=False, size=3000, parent=root)
        file2 = FSNode(name="file2.zip", path="C:\\test_root\\file2.zip", is_dir=False, size=2000, parent=root)
        root.add_child(file1)
        root.add_child(file2)
        root.items_count = 2

        self.app.tree_view.populate(root)
        self.app.update()

        top_files = [
            FileInfo(name="file1.mp4", path="C:\\test_root\\file1.mp4", size=3000, extension=".mp4"),
            FileInfo(name="file2.zip", path="C:\\test_root\\file2.zip", size=2000, extension=".zip"),
        ]
        self.app.top_files_view.populate(top_files)
        self.app.update()

        self.assertEqual(len(self.app.top_files_view._files), 2)
        self.assertEqual(len(self.app.tree_view._iid_to_node), 3) # root + 2 children


if __name__ == "__main__":
    unittest.main()
