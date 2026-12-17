# Zasady każdego zlecenia

Pracujesz jako wykonawca w osobnej kopii repozytorium DiscsAnalyzer (git worktree). Prowadzi Claude Code: on odbiera wynik i decyduje, co trafi do głównej gałęzi.

- Najpierw przeczytaj fragmenty `CLAUDE.md` potrzebne do zadania (architektura, model danych, znane błędy), potem pliki wymienione w zleceniu.
- Zmieniaj i twórz **tylko** pliki z listy „Pliki, które wolno zmienić”. Zmiana innego pliku unieważnia całe zlecenie. Jeśli zadania nie da się zrobić bez innego pliku, nie zmieniaj go, tylko napisz to w raporcie.
- Nie rób commitów, nie zmieniaj gałęzi, nie scalaj i nie wypychaj. Nie instaluj pakietów i nie zmieniaj `requirements.txt` (piaskownica nie ma sieci).
- Nie czytaj ani nie otwieraj niczego poza tym folderem.
- Nie zmieniaj funkcji usuwających pliki (`move_to_recycle_bin`, `open_in_explorer` w `utils.py`, `_handle_context_delete` w widokach) i nie dodawaj w kodzie aplikacji nowych wywołań `send2trash`, `os.remove`, `shutil.rmtree` itp. Skrypt to sprawdza i odrzuca takie zlecenie.
- Kod: Python 3.12, podpowiedzi typów jak w istniejących plikach, komunikaty w interfejsie po angielsku. Styl jak w sąsiednich plikach.
- Testy: zwykły `unittest` w `tests/` (bez pytest). Pliki i foldery testowe twórz tylko w `tempfile.mkdtemp()` / `tempfile.TemporaryDirectory()` i usuwaj je po teście. Nigdy nie skanuj ani nie usuwaj prawdziwych dysków i folderów użytkownika. Nowe testy logiki nie tworzą okien Tk, chyba że zlecenie mówi inaczej.
- Nie zgaduj tego, czego zlecenie nie określa. Wybierz najprostsze rozwiązanie i nazwij je w raporcie.
- Przed końcem uruchom testy poleceniem z listy i popraw błędy, za które odpowiadasz. Jeśli piaskownica nie pozwoli ich uruchomić, napisz to w raporcie: skrypt i tak sprawdzi wynik. Testy tworzące junction (`mklink /J`, np. w `test_regressions.py`) w piaskownicy nie przechodzą z braku uprawnień: nie poprawiaj ich, skrypt uruchamia je poza piaskownicą. `git status` / `git diff` w piaskownicy zwykle nie działają (metadane worktree są poza folderem).

Ostatnia wiadomość to raport, najwyżej 15 linii:
1. Zrobione: jedno zdanie.
2. Pliki: lista.
3. Testy: liczba przechodzących i nieprzechodzących.
4. Decyzje i założenia, których zlecenie nie przesądzało.
5. Wątpliwości lub to, czego nie zrobiłeś.
