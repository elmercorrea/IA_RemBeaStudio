@echo off
setlocal
cd /d "%~dp0"

if not exist "shau_Local.py" (
    echo No se encontro shau_Local.py en:
    echo %CD%
    echo Extrae todos los archivos del proyecto antes de iniciar SHAU.
    pause
    exit /b 1
)

where ollama >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
        set "PATH=%LOCALAPPDATA%\Programs\Ollama;%PATH%"
    ) else if exist "%ProgramFiles%\Ollama\ollama.exe" (
        set "PATH=%ProgramFiles%\Ollama;%PATH%"
    ) else (
        echo Ollama no esta instalado o Windows no encuentra ollama.exe.
        echo Instala Ollama desde: https://ollama.com/download
        echo Despues abre Ollama, vuelve a abrir esta ventana y ejecuta:
        echo ollama pull llama3.2:3b
        pause
        exit /b 1
    )
)

where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    set "PYTHON_CMD=py -3"
) else (
    set "PYTHON_CMD=python"
)

%PYTHON_CMD% -m pip show requests >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo Instalando dependencias...
    %PYTHON_CMD% -m pip install -r requirements.txt
)

%PYTHON_CMD% shau_Local.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Si falta una dependencia, instala las dependencias con:
    echo python -m pip install -r requirements.txt
    pause
)
