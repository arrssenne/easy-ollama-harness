@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
cd /d "%ROOT%"

echo ============================================================
echo   Easy Ollama Harness - Installation locale Windows
echo ============================================================
echo.

if not exist "%ROOT%\.venv\Scripts\python.exe" (
    echo [1/2] Creation de l'environnement virtuel Python .venv...
    where python >nul 2>&1
    if errorlevel 1 (
        echo [ERREUR] Python est introuvable dans le PATH Windows.
        exit /b 1
    )
    python -m venv "%ROOT%\.venv"
    if errorlevel 1 (
        echo [ERREUR] Echec de creation de .venv.
        exit /b 1
    )
) else (
    echo [1/2] Environnement virtuel .venv deja present.
)

echo [2/2] Installation des dependances Python...
"%ROOT%\.venv\Scripts\python.exe" -m pip install --upgrade -r "%ROOT%\requirements.txt"
if errorlevel 1 (
    echo [ERREUR] Echec de l'installation Python.
    exit /b 1
)

echo.
echo [OK] Installation terminee. Lance l'application avec Lancer_Easy_Ollama_Harness.bat
exit /b 0
