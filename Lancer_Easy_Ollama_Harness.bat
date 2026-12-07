@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
cd /d "%ROOT%"

set "PYTHON_EXE=%ROOT%\.venv\Scripts\python.exe"
set "APP_URL=http://127.0.0.1:8769"

if not exist "%PYTHON_EXE%" (
    echo [ERREUR] Environnement Python introuvable : "%PYTHON_EXE%"
    echo          Executez d'abord Install.bat.
    exit /b 1
)

echo ============================================================
echo   Easy Ollama Harness - Demarrage du serveur local
echo ============================================================
echo   URL locale : %APP_URL%
echo   Appuyez sur Ctrl+C pour arreter le serveur.
echo.

powershell -NoProfile -Command "$procs = Get-CimInstance Win32_Process; $liveIds = @($procs | ForEach-Object { $_.ProcessId }); $listenPids = @(Get-NetTCPConnection -LocalPort 8769 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique); $roots = [System.Collections.Generic.HashSet[int]]::new(); foreach ($p in $procs) { if (($p.CommandLine -match 'uvicorn' -and $p.CommandLine -match '8769') -or ($listenPids -contains $p.ProcessId -and ($p.CommandLine -match 'Easy Ollama Harness|uvicorn|backend\.main:app' -or $p.ExecutablePath -match 'Easy Ollama Harness'))) { [void]$roots.Add([int]$p.ProcessId) } }; foreach ($lp in $listenPids) { if ($liveIds -notcontains $lp) { [void]$roots.Add([int]$lp) } }; for ($i = 0; $i -lt 3; $i++) { foreach ($p in $procs) { if ($roots.Contains([int]$p.ParentProcessId)) { [void]$roots.Add([int]$p.ProcessId) } } }; foreach ($id in $roots) { if ($id -ne $PID -and ($liveIds -contains $id)) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue } }" >nul 2>&1

start "" /B "%PYTHON_EXE%" -c "import time, webbrowser; time.sleep(2.0); webbrowser.open('http://127.0.0.1:8769')"

"%PYTHON_EXE%" -m uvicorn backend.main:app --host 127.0.0.1 --port 8769
exit /b %ERRORLEVEL%
