# Współpraca Claude Code i Antigravity CLI (Gemini)

Dwa agenty pracują nad tym samym repozytorium. Claude Code prowadzi pracę, Antigravity CLI (`agy`, modele Gemini) wykonuje zlecone zadania. Celem jest oszczędzanie limitów obu narzędzi bez psucia sobie nawzajem pracy. Ten sam układ działa w projektach FileSynchronizer i 3DHomeBuildAndView; tutaj sprawdzeniem jest `python -m unittest discover -s tests`.

## Role

| Claude Code (prowadzący) | Antigravity CLI (wykonawca) |
|---|---|
| rozmowa z użytkownikiem, decyzje, plan etapu | zadania z gotowym opisem: nowe testy, czysty helper w `utils.py` / `models.py` |
| `scanner.py`, `ui/main_window.py`, ścieżki usuwania i wszystko, co łączy moduły | powtarzalne zmiany w wielu plikach według wzoru |
| odbiór każdego zlecenia: zmiany, testy, aplikacja | przeszukanie lub streszczenie dużych plików i logów |
| commity na `main` i scalanie gałęzi | dokumentacja według podanego zakresu, drugi przegląd zmian |

Drobnej poprawki w pliku, który Claude ma już przed sobą, nie zleca się: opis i odbiór kosztują więcej niż sama zmiana. Zlecenie opłaca się, gdy wykonawca przeczyta lub napisze dużo więcej, niż zajmie opis i sprawdzenie wyniku.

## Żeby agenty nie psuły sobie pracy

1. **Osobne miejsca.** `agy` nigdy nie pracuje w głównym folderze. Każde zlecenie dostaje własny `git worktree` w `%USERPROFILE%\.agy-worktrees\DiscsAnalyzer\<zadanie>` (poza OneDrive) na gałęzi `agy/<zadanie>`, zrobiony z ostatniego commita (`tools/zlec-gemini.mjs`). Główny folder należy do Claude i użytkownika.
2. **Przed zleceniem jest commit.** Worktree widzi tylko zatwierdzone pliki. Zmiany, których wykonawca ma użyć, najpierw idą do commita.
3. **Lista plików.** Zlecenie wymienia pliki, które wolno zmienić. Skrypt porównuje to z rzeczywistymi zmianami i oznacza zlecenie jako nieudane, jeśli wykonawca ruszył coś innego. Nie ufamy deklaracji, tylko `git diff`.
4. **Jeden pisarz na plik.** Dwa zlecenia działające jednocześnie nie mogą mieć wspólnego pliku. Skrypt odmawia zlecenia, jeśli lista zawiera plik zarezerwowany dla Claude: instrukcje agentów (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`), `tools/`, `docs/orkiestracja.md`, `.gitignore`, `requirements.txt`, `run.bat`, `disc_analyzer/scanner.py`, `disc_analyzer/ui/main_window.py`. To w nich spotyka się cała aplikacja (wątek skanera, kolejka, synchronizacja widoków).
5. **Usuwanie plików użytkownika zmienia tylko Claude.** `utils.py`, `tree_view.py` i `top_files_view.py` wolno zlecić, ale funkcje `move_to_recycle_bin`, `open_in_explorer` i `_handle_context_delete` muszą zostać bez zmian, a w kodzie aplikacji nie może przybyć żadne `send2trash` / `os.remove` / `shutil.rmtree` / `unlink`. Skrypt porównuje treść tych funkcji z commitem bazowym i odrzuca zlecenie, które je zmienia.
6. **Scala tylko Claude.** Wykonawca nie robi commitów na `main`, nie scala i nie wypycha. Commit na gałęzi `agy/…` robi skrypt. Claude czyta zmiany (`git diff main...agy/<zadanie>`), uruchamia testy i dopiero wtedy przenosi je na `main` jednym commitem.
7. **Wynik sprawdza skrypt.** Po pracy wykonawcy skrypt sam uruchamia `unittest -v` i czyta z wyjścia liczbę testów i nieudane przypadki. Raport wykonawcy o tym, że „testy przechodzą”, niczego nie dowodzi.

## Stan prac

Plan etapu w `docs/plany/` jest jedynym miejscem, w którym zapisuje się stan zadań. Każde zadanie ma tam numer, wykonawcę, listę plików i stan:
`[ ]` do zrobienia, `[~]` w trakcie (z nazwą gałęzi), `[?]` czeka na odbiór, `[x]` przyjęte na `main`. Stan zmienia Claude; tylko `[x]` oznacza, że zadanie jest gotowe.

## Zlecenie

`node tools/zlec-gemini.mjs --zadanie T1 --opis tools/zlecenia/T1.md --pliki "tests/test_utils.py"`

Opcje: `--model` (domyślnie `gemini-4-carbon-high`), `--poprawki 1` (ile razy oddać wykonawcy nieudane sprawdzenie), `--limit 30m` (czas jednej tury `agy`), `--min-limit 15` (próg limitu Gemini w %). `--pliki` przyjmuje listę po przecinku i wzorce `*` / `**`.

Skrypt:
1. odmawia, jeśli lista plików zawiera plik zarezerwowany dla Claude albo gdy limit Gemini (`agy usage`) spadł poniżej 15%,
2. tworzy worktree i gałąź, a w nim własne `.venv` (ignorowane przez git): venv z bazowego Pythona (`home` z `.venv\pyvenv.cfg` głównego folderu) i kopia pakietów z `.venv\Lib\site-packages` głównego folderu, bez pip. Piaskownica `agy` nie ma sieci na `pip install` ani dostępu do `.venv` głównego folderu,
3. do opisu dopisuje wspólne zasady z `tools/agy/zasady-zlecenia.md` i uruchamia `agy` bez okna, w trybie edycji, w piaskownicy i bez `--dangerously-skip-permissions`; wolno mu uruchomić tylko `.venv\Scripts\python.exe -m unittest discover -s tests`, `git status`, `git diff` (`git` w piaskownicy zwykle nie działa, bo metadane worktree leżą w `.git` głównego folderu),
4. sprawdza listę plików, chronione funkcje usuwające i testy; jeśli testy nie przejdą, oddaje wykonawcy wynik (domyślnie raz, `--poprawki`),
5. robi commit na gałęzi i wypisuje krótki raport; pełny zapis rozmowy zostaje w `<worktree>.zapis.txt`, raport w `<worktree>.raport.md`. Kod wyjścia 0 = do odbioru, 2 = nieudane, 1 = odmowa lub błąd skryptu.

Po odbiorze `--zadanie <id> --sprzataj` usuwa worktree i gałąź (piaskownica `agy` zostawia na nich blokadę usuwania, którą skrypt zdejmuje).

Testy `test_ui.py` i `test_end_to_end.py` tworzą prawdziwe okno, więc skrypt trzeba uruchamiać w sesji z pulpitem.

Opis zlecenia (`tools/zlecenia/<zadanie>.md`) zawiera:
- cel w jednym zdaniu i miejsce w planie etapu,
- wejście i wyjście: nazwy klas i funkcji, sygnatury, kształt danych,
- wzór do naśladowania (istniejący plik i funkcja),
- czego nie robić,
- testy, które mają powstać, z konkretnymi sprawdzeniami.

## Limity i przekazanie pracy

- Claude nie czyta pełnych zapisów pracy wykonawcy, tylko raport skryptu i zmiany.
- Gdy Claude kończy się limit: zatrzymuje się po skończonym kroku, zapisuje stan zadań w planie etapu i podaje gotowe polecenie `tools/zlec-gemini.mjs` dla następnego zadania. Gemini może je wykonać, ale nadal na własnej gałęzi; odbiór czeka na Claude.
- Gdy kończy się limit Gemini: skrypt odmawia zlecenia i Claude robi zadanie sam albo czeka.

## Prywatność

Kod wysyłany do Gemini trafia do Google. W repozytorium nie ma danych użytkownika: aplikacja nic nie zapisuje na dysku poza skanowaniem w pamięci. W opisach zleceń nie podaje się prawdziwych ścieżek, nazw dysków ani etykiet woluminów; w przykładach `C:\Przyklad\Folder`, w testach foldery z `tempfile`.
