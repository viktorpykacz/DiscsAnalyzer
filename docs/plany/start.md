# Plan: start współpracy z Gemini i znane błędy

Status: plan, 2026-12-17. Repozytorium git i narzędzie `tools/zlec-gemini.mjs` powstały 2026-12-17 (zasady w `docs/orkiestracja.md`).

Stany: `[ ]` do zrobienia, `[~]` w trakcie (gałąź), `[?]` czeka na odbiór, `[x]` przyjęte na `main`. Wykonawca: **C** = Claude, **G** = Gemini.

## Etap 0: narzędzie

| # | Stan | Wyk. | Zadanie | Pliki |
|---|---|---|---|---|
| T0 | [x] | G | **Próbne zlecenie**: testy `format_time` i `truncate_path`. Opis: `tools/zlecenia/T0.md`. Sprawdza obieg worktree → piaskownica → testy → raport → `--sprzataj`. 2026-12-17: obieg działa (24/24 testów), gałąź usunięta bez scalania — to była tylko próba. | `tests/test_utils_format.py` (nowy) |

## Etap A: znane błędy (z `CLAUDE.md`)
Wszystkie dotykają skanera, `main_window.py` albo ścieżek usuwania, więc robi Claude. 2026-12-17: wszystkie naprawione przez Claude test-first, w `main` od commita `d0d20bd` (testy w `tests/test_regressions.py`).

| # | Stan | Wyk. | Zadanie | Pliki |
|---|---|---|---|---|
| A1 | [x] | C | **Skaner nie wchodzi w junctiony NTFS** (`entry.is_junction()`): dziś liczone podwójnie, pętla kończy skan `RecursionError`. Poprawić też README. | `scanner.py`, `README.md` |
| A2 | [x] | C | **Podwójne odejmowanie rozmiaru** przy usunięciu pliku obecnego w Top 100 (widoki wołają się nawzajem). | `ui/main_window.py`, `ui/tree_view.py`, `ui/top_files_view.py` |
| A3 | [x] | C | **Usunięcie z Top 100 pliku w nierozwiniętym folderze** nie zmienia modelu drzewa: fallback na `self._root_node.find_node(path)`. | `ui/tree_view.py` |
| A4 | [x] | C | **Sortowanie kolumn drzewa** nic nie zmienia (`_insert_children` zawsze sortuje po rozmiarze, brak gałęzi `"percent"`). | `ui/tree_view.py`, `models.py` |
| A5 | [x] | C | README wymienia nieistniejący `wymagania.txt`. | `README.md` |

## Etap B: testy (dla Gemini po etapie A)

| # | Stan | Wyk. | Zadanie | Pliki |
|---|---|---|---|---|
| B1 | [x] | C | Testy regresji A1 (junction w `tempfile`, `mklink /J`), A3 i A4 — napisał Claude razem z poprawkami (na prawdziwym `MainWindow`). | `tests/test_regressions.py` |
