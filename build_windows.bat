@echo off
REM ==============================================================================
REM build_windows.bat - Script di compilazione PyInstaller per Windows
REM Genera il pacchetto standalone portable di Traduttore PDF Offline
REM ==============================================================================

echo [1/3] Verifica ambiente Python e dipendenze...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRORE] Python non e' installato o non si trova nel PATH di sistema.
    pause
    exit /b 1
)

echo [2/3] Installazione/Aggiornamento PyInstaller...
pip install pyinstaller pyinstaller-hooks-contrib >nul 2>&1

echo [3/3] Compilazione con PyInstaller (TraduttorePDF.spec)...
pyinstaller --clean --noconfirm TraduttorePDF.spec

if errorlevel 1 (
    echo [ERRORE] La compilazione e' fallita. Controlla i log sopra.
    pause
    exit /b 1
)

echo ==============================================================================
echo [SUCCESSO] Compilazione completata!
echo Il pacchetto portable si trova nella cartella: dist\TraduttorePDF_Portable\
echo Eseguibile: dist\TraduttorePDF_Portable\TraduttorePDF.exe
echo ==============================================================================
pause
