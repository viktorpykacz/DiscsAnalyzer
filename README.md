# DiscsAnalyzer 💽

Modern, intuitive Windows desktop application for disk space analysis (similar to WinDirStat / TreeSize), written in Python 3.11+.

---

## 🌟 Główne Funkcje (Core Features)

1. **Wybór dysków i folderów (Drive & Folder Selector)**
   - Automatyczne wykrywanie wszystkich podłączonych dysków (partycje lokalne, dyski zewnętrzne, pendrive'y USB) za pomocą biblioteki `psutil`.
   - Podgląd całkowitej, zajętej i wolnej przestrzeni z kolorowym paskiem postępu (zielony/niebieski < 75%, pomarańczowy 75–90%, czerwony ≥ 90%).
   - Przycisk wyboru dowolnego katalogu użytkownika (**📁 Select Custom Folder**).
   - Odświeżanie listy dysków w locie (**🔄**).

2. **Wydajny skaner asynchroniczny (High-Performance Asynchronous Scanner)**
   - Rekurencyjne skanowanie przy użyciu szybkiego `os.scandir()`.
   - Praca na osobnym wątku roboczym (`threading.Thread`) — interfejs GUI nigdy się nie zawiesza.
   - Możliwość zatrzymania skanowania w dowolnym momencie przyciskiem **⏹ Stop Scan** (`threading.Event`).
   - Bezpieczna obsługa błędów: ignorowanie `PermissionError`, `FileNotFoundError`, `OSError` (foldery systemowe, `$Recycle.Bin`, `System Volume Information`) oraz pomijanie dowiązań symbolicznych i junction points NTFS (`is_symlink()` / `is_junction()`), dzięki czemu dane nie są liczone podwójnie, a pętle junction nie zawieszają skanu.
   - Pasek statusu z podglądem na żywo: aktualnie skanowana ścieżka, liczba plików i folderów, rozmiar, czas trwania.

3. **Nowoczesny interfejs graficzny i wizualizacja danych (Intuitive UI & Data Visualization)**
   - Motyw Dark Mode: połączenie nowoczesnego `customtkinter` ze stylizowanymi widokami `ttk.Treeview` (motyw `clam`).
   - **Widok podzielony (Split View)** oraz przełącznik widoków:
     - **📁 Directory Tree (Drzewo katalogów):** hierarchiczne drzewo posortowane malejąco po rozmiarze. Kolumny: `Name`, `Size`, `% of Parent` (pasek ASCII/Unicode `████░░░░ 50.0%`), `Items Count`, `Full Path`. Leniwe ładowanie podfolderów (lazy loading) gwarantujące natychmiastową responsywność.
     - **🔥 Top 100 Files (100 największych plików):** płaska tabela największych plików znalezionych na skanowanym dysku/katalogu (zarządzana w czasie rzeczywistym przez min-heap `heapq`).

4. **Interaktywne akcje (Interactive Actions & Context Menu)**
   - **Otwórz w Eksploratorze Windows (Open in Explorer):** bezpośrednie otwarcie folderu lub zaznaczenie pliku (`explorer /select, <path>`).
   - **Bezpieczne usuwanie do Kosza (Move to Recycle Bin):** bezpieczne przenoszenie plików/folderów do Kosza Windows za pomocą `send2trash` z oknem potwierdzenia.
   - **Dynamiczna aktualizacja rozmiarów:** po usunięciu elementu rozmiary i procenty przodków w drzewie oraz w tabeli Top 100 przeliczają się natychmiastowo.
   - **Kopiowanie ścieżki (Copy Path)** do schowka systemowego.
   - **Ponowne skanowanie (Rescan):** możliwość ponownego przeskanowania całego celu lub wybranego folderu z menu podręcznego.

---

## 🛠 Wymagania i Instalacja

### Wymagania systemowe
- Python 3.11 lub nowszy
- System operacyjny: Windows 10 / 11

### Instalacja zależności
```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

Plik `requirements.txt`:
```txt
customtkinter>=5.2.0
psutil>=5.9.0
send2trash>=1.8.0
```

---

## 🚀 Uruchomienie aplikacji

### Szybkie uruchomienie (Zalecane)
Wystarczy dwukrotnie kliknąć plik **`run.bat`** w folderze głównym:
- Skrypt automatycznie wykryje lub utworzy środowisko wirtualne `.venv` i doinstaluje wymagane pakiety.
- Uruchamia aplikację w trybie czystego okna desktopowego (za pomocą `pythonw.exe`, bez wiszącego czarnego okna konsoli w tle).
- Opcjonalnie: można uruchomić z parametrem `run.bat --console`, aby widzieć logi w konsoli.

### Uruchomienie z terminala
```bash
.\.venv\Scripts\python.exe app.py
```

---

## 🧪 Testy automatyczne

Aplikacja zawiera pełen zestaw testów jednostkowych i integracyjnych:
```bash
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

---

## 📂 Struktura projektu

```
DiscsAnalyzer/
├── app.py                      # Punkt wejściowy do uruchomienia aplikacji
├── requirements.txt            # Zależności biblioteczne
├── README.md                   # Dokumentacja projektu
├── tests/                      # Zestaw testów automatycznych
│   ├── test_analyzer.py        # Testy modeli, narzędzi i skanera
│   ├── test_ui.py              # Testy integracji interfejsu graficznego
│   ├── test_end_to_end.py      # Test pełnego cyklu skanowania i usuwania
│   └── test_regressions.py     # Testy regresji: synchronizacja usuwania, sortowanie, junctions
└── disc_analyzer/              # Główny pakiet aplikacji
    ├── __init__.py
    ├── models.py               # Modele danych: FSNode, FileInfo, DriveInfo, ScanResult
    ├── scanner.py              # Asynchroniczny skaner z wątkiem w tle i min-heap
    ├── utils.py                # Formatowanie bajtów, paski %, ikony, Explorer, Kosz
    ├── theme.py                # Konfiguracja ciemnego motywu TTK/CTk
    └── ui/
        ├── __init__.py
        ├── main_window.py      # Główne okno aplikacji
        ├── drive_selector.py   # Pasek wyboru dysków, folderów i wskaźnik zajętości
        ├── tree_view.py        # Hierarchiczny widok drzewa z lazy-loading
        ├── top_files_view.py   # Tabela 100 największych plików
        └── context_menu.py     # Menu kontekstowe pod prawym przyciskiem myszy
```
