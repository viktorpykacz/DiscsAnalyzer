@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

:: Sprawdzenie czy srodowisko wirtualne istnieje, jesli nie - utworzenie i instalacja
if not exist ".venv\Scripts\python.exe" (
    echo ========================================================
    echo   Pierwsze uruchomienie: konfiguracja srodowiska .venv
    echo ========================================================
    echo Tworzenie srodowiska wirtualnego...
    python -m venv .venv
    if errorlevel 1 (
        echo BLAD: Nie znaleziono Pythona w systemie. Zainstaluj Python 3.11+.
        pause
        exit /b 1
    )
    echo Instalowanie bibliotek z requirements.txt...
    call ".\.venv\Scripts\pip.exe" install -r requirements.txt
    if errorlevel 1 (
        echo BLAD: Instalacja bibliotek nie powiodla sie.
        pause
        exit /b 1
    )
    echo Konfiguracja zakonczona sukcesem!
    echo.
)

:: Jesli przekazano parametr --console lub -c, uruchom z widoczna konsola
if "%1"=="--console" goto run_console
if "%1"=="-c" goto run_console

:: Standardowe uruchomienie bez czarnego okna konsoli w tle
start "" ".\.venv\Scripts\pythonw.exe" "app.py" %*
exit /b 0

:run_console
echo Uruchamianie DiscsAnalyzer w trybie konsoli...
".\.venv\Scripts\python.exe" "app.py" %*
if errorlevel 1 (
    echo.
    echo Aplikacja zostala zamknieta z kodem bledu: %errorlevel%
    pause
)
