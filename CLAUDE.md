# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

DiscsAnalyzer — a WinDirStat/TreeSize-style disk usage analyzer for Windows, Python 3.11+ (the local `.venv` is 3.12) with `customtkinter` + styled `ttk.Treeview`, `psutil` (drive list) and `send2trash` (deletion). UI strings are in English; README is in Polish. Git repository on branch `main` since 2026-12-17.

## Commands

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py                    # or run.bat (pythonw, no console); run.bat --console shows tracebacks
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m unittest tests.test_analyzer.TestScanner                         # one class
.\.venv\Scripts\python.exe -m unittest tests.test_analyzer.TestScanner.test_scanner_execution  # one test
```

No linter/formatter is configured. Tests are plain `unittest` (no pytest in the venv). `test_ui.py` / `test_end_to_end.py` create a real `MainWindow`, so they need a desktop session; the `invalid command name "...update"` / `check_dpi_scaling` lines printed during them are CustomTkinter `after` callbacks firing on destroyed windows and are harmless.

## Architecture

**Threading model.** `DiskScanner` (`disc_analyzer/scanner.py`) runs on a daemon thread and never touches Tk. It communicates only through a `queue.Queue` owned by `MainWindow`: throttled `ScanProgress` messages (every 80 ms) and exactly one final `ScanResult` (also on cancel/error — `cancelled` / `error_message` flags, partial tree included). `MainWindow._process_queue` polls with `after(50, ...)` and stops polling once the result arrives. Cancellation is a shared `threading.Event` checked per directory entry. Any new scanner → UI data must go through this queue.

**Scanner.** Recursive `os.scandir` that skips symlinks and NTFS junctions (`_is_junction`; other reparse points such as OneDrive placeholders are scanned), sizes accumulated bottom-up into an `FSNode` tree; all `OSError`s on individual entries/directories are swallowed (folder just shows smaller). Top 100 files are tracked during the walk with a min-heap of `(size, counter, FileInfo)`; zero-byte files are never recorded. The whole tree is sorted by size descending once, at the end, on the worker thread.

**Data model (`models.py`).** `FSNode` holds the full scanned tree (`children` list + `_children_by_path` index, `parent` back-reference, recursive `items_count`, `file_count`, `dir_count`). Paths are `os.path.normpath`-ed and are the identity used everywhere (lookups, deletion sync between views). `propagate_delta` walks up to the root after a deletion. `FileInfo` (Top 100 rows) is a separate object from the `FSNode` for the same file.

**Views.** `DirectoryTreeView` lazy-loads: only the root and its direct children are inserted; collapsed folders get a `__dummy_<iid>__` child and are expanded on `<<TreeviewOpen>>` (resolved via `tree.focus()`). Each level is sorted by the current column when inserted, so column sorting is lazy too. The view attaches a dynamic `tree_iid` attribute to each `FSNode` it renders and keeps `_iid_to_node` / `_path_to_node` maps **only for rendered nodes**. `TopFilesView` is a flat table over a list of `FileInfo`; rank = current row position.

**Deletion flow.** Three entry points (toolbar button in each view, and `ActionContextMenu`) each confirm and call `utils.move_to_recycle_bin`, then call the view's `_handle_context_delete(path)`, which updates its own model and fires `on_item_deleted(path, size, is_dir)`. `MainWindow._on_tree_item_deleted` / `_on_top_file_deleted` then update the status-bar total and sync the *other* view silently (`top_files_view.remove_files_under_path`, `tree_view.remove_path(path, notify=False)`). Never call the other view's `_handle_context_delete` from the window: it notifies back and the size is subtracted twice. `remove_path` falls back to `FSNode.find_node` for nodes in never-expanded folders. "Rescan This Folder" calls `MainWindow.start_scan(subfolder)`, which replaces the whole view with the subfolder.

**Other.** `theme.py` owns colours and the `clam` ttk style.

## Working with Antigravity CLI (Gemini)

Claude leads; Gemini (`agy`) executes well-specified tasks. Full rules (Polish): `docs/orkiestracja.md`; rules appended to every order: `tools/agy/zasady-zlecenia.md`; order descriptions: `tools/zlecenia/<id>.md`; task state: plans in `docs/plany/`.

```powershell
node tools/zlec-gemini.mjs --zadanie T1 --opis tools/zlecenia/T1.md --pliki "tests/test_x.py"
node tools/zlec-gemini.mjs --zadanie T1 --sprzataj
```

Options: `--model`, `--poprawki`, `--limit`, `--min-limit`. Exit code 0 = ready for review, 2 = failed checks, 1 = refused. Report and transcript sit next to the worktree (`<id>.raport.md`, `<id>.zapis.txt`). `--sprzataj` removes the worktree and branch after review. Run from a desktop session (UI tests open windows). Rules:

- Delegate only tasks where the executor reads/writes much more than the spec and review cost: new tests, a pure helper in `utils.py`/`models.py`, repetitive edits, summarising large files. Small fixes in a file Claude already has open are not delegated.
- `agy` works only in its own worktree (`%USERPROFILE%\.agy-worktrees\DiscsAnalyzer\<id>`, outside OneDrive) on branch `agy/<id>`, made from the last commit — commit before delegating.
- Each order lists the files it may change; the script checks `git diff` against that list and runs the tests itself (here: `.venv\Scripts\python.exe -m unittest discover -s tests` with a per-worktree `.venv` built from the base Python plus a copy of the main `.venv`'s site-packages, since the sandbox has no network for `pip install` and cannot reach the main `.venv`). The executor's own "tests pass" proves nothing.
- Claude-only files (the script refuses them): agent instructions (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`), `tools/`, `docs/orkiestracja.md`, `.gitignore`, `requirements.txt`, `run.bat`, `scanner.py`, `ui/main_window.py`. Deletion paths may sit in a delegated file, but the order fails if `move_to_recycle_bin` / `open_in_explorer` (`utils.py`) or `_handle_context_delete` (both views) differ from the base commit, or if app code gains a new `send2trash` / `os.remove` / `shutil.rmtree` / `unlink` call.
- Only Claude merges to `main`, after reading `git diff main...agy/<id>` and running the tests. Task state lives in a plan under `docs/plany/` (`[ ]` / `[~]` / `[?]` / `[x]`).
- Order descriptions never contain real user paths or drive names.
