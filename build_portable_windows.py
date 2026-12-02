#!/usr/bin/env python3
"""
build_portable_windows.py - Generatore del pacchetto Windows 64-bit Portable 100% Offline.

Questo script scarica il runtime ufficiale Python 3.11.9 (NuGet PSF, comprensivo di Tkinter),
scarica i wheel binari win_amd64 di PyMuPDF, ctranslate2 e sentencepiece,
include il modello di traduzione locale e i file sorgente, creando:
  - dist/TraduttorePDF_Windows_Portable/
  - dist/TraduttorePDF_Windows_Portable.zip
"""

import os
import sys
import shutil
import urllib.request
import zipfile
import subprocess
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
BUILD_DIR = BASE_DIR / "build"
DIST_DIR = BASE_DIR / "dist"
PORTABLE_DIR = DIST_DIR / "TraduttorePDF_Windows_Portable"
ZIP_OUTPUT = DIST_DIR / "TraduttorePDF_Windows_Portable.zip"

NUGET_PYTHON_URL = "https://www.nuget.org/api/v2/package/python/3.11.9"


def log(msg: str):
    print(f"[BUILD-PORTABLE] {msg}")


def download_file(url: str, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        log(f"File già presente: {dest.name}")
        return
    log(f"Download di {url} in {dest}...")
    urllib.request.urlretrieve(url, dest)
    log(f"Download completato: {dest.name} ({dest.stat().st_size // (1024*1024)} MB)")


def step_1_setup_runtime():
    """Scarica ed estrae il runtime Python 3.11.9 da NuGet (completo di Tkinter)."""
    log("=== FASE 1: Configurazione Runtime Python 3.11.9 Windows ===")
    nuget_zip = BUILD_DIR / "python.3.11.9.nupkg"
    download_file(NUGET_PYTHON_URL, nuget_zip)

    runtime_dir = PORTABLE_DIR / "runtime"
    if runtime_dir.exists():
        shutil.rmtree(runtime_dir)
    runtime_dir.mkdir(parents=True, exist_ok=True)

    log(f"Estrazione runtime in {runtime_dir}...")
    with zipfile.ZipFile(nuget_zip, "r") as z:
        prefix = "tools/"
        for member in z.namelist():
            if member.startswith(prefix) and not member.endswith("/"):
                rel_path = member[len(prefix):]
                target_file = runtime_dir / rel_path
                target_file.parent.mkdir(parents=True, exist_ok=True)
                with z.open(member) as src, open(target_file, "wb") as dst:
                    shutil.copyfileobj(src, dst)

    log("Runtime estratto con successo.")


def step_2_download_wheels():
    """Scarica i wheel precompilati per win_amd64 ed estrae in site-packages."""
    log("=== FASE 2: Download ed estrazione librerie Python Windows ===")
    wheels_dir = BUILD_DIR / "win_wheels"
    wheels_dir.mkdir(parents=True, exist_ok=True)

    # Trova pip dell'ambiente corrente
    pip_candidates = [
        BASE_DIR / ".venv" / "bin" / "pip",
        BASE_DIR / ".venv" / "Scripts" / "pip.exe",
        Path(sys.executable).parent / "pip",
    ]
    pip_cmd = None
    for p in pip_candidates:
        if p.exists():
            pip_cmd = str(p)
            break
    if not pip_cmd:
        pip_cmd = "pip"

    packages = ["PyMuPDF", "ctranslate2", "sentencepiece"]
    log(f"Download dei wheel binari Windows (win_amd64, Python 3.11) per: {', '.join(packages)}")

    cmd = [
        pip_cmd, "download",
        "--dest", str(wheels_dir),
        "--platform", "win_amd64",
        "--python-version", "3.11",
        "--implementation", "cp",
        "--abi", "cp311",
        "--only-binary=:all:",
    ] + packages

    subprocess.check_call(cmd)

    site_packages = PORTABLE_DIR / "runtime" / "Lib" / "site-packages"
    site_packages.mkdir(parents=True, exist_ok=True)

    log(f"Estrazione wheel in {site_packages}...")
    wheel_files = list(wheels_dir.glob("*.whl"))
    for whl in wheel_files:
        log(f" - Estrazione {whl.name}")
        with zipfile.ZipFile(whl, "r") as z:
            z.extractall(site_packages)

    log("Tutte le dipendenze sono state estratte correttamente.")


def step_3_copy_app_and_models():
    """Copia sorgenti, modello di traduzione e cartelle I/O."""
    log("=== FASE 3: Copia codice applicativo e modello offline ===")
    
    # 1. Modello
    src_model = BASE_DIR / "models" / "opus-mt-en-it-ct2"
    dst_model = PORTABLE_DIR / "models" / "opus-mt-en-it-ct2"
    if src_model.exists():
        log(f"Copia del modello {src_model} -> {dst_model}...")
        if dst_model.exists():
            shutil.rmtree(dst_model)
        shutil.copytree(src_model, dst_model)
    else:
        log(f"ATTENZIONE: Modello {src_model} non trovato!")

    # 2. File di codice
    app_files = [
        "translator.py",
        "pdf_processor.py",
        "translate_pdf.py",
        "gui_app.py",
    ]
    for fname in app_files:
        src = BASE_DIR / fname
        if src.exists():
            shutil.copy2(src, PORTABLE_DIR / fname)
            log(f"Copiato: {fname}")

    # 3. Cartelle Input e Output
    (PORTABLE_DIR / "Input").mkdir(parents=True, exist_ok=True)
    (PORTABLE_DIR / "Output").mkdir(parents=True, exist_ok=True)
    log("Create cartelle Input e Output.")


def step_4_create_launchers():
    """Crea gli script di avvio per Windows (.bat, .vbs e guida)."""
    log("=== FASE 4: Creazione launcher Windows (.bat, .vbs, LEGGIMI.txt) ===")

    # 1. Launcher GUI normale (pythonw.exe senza console)
    bat_gui = PORTABLE_DIR / "Avvia_Traduttore_PDF.bat"
    bat_gui.write_text(
        '@echo off\r\n'
        'cd /d "%~dp0"\r\n'
        'start "" "%~dp0runtime\\pythonw.exe" "%~dp0gui_app.py"\r\n',
        encoding="utf-8"
    )

    # 2. Launcher GUI con console di debug visibile
    bat_debug = PORTABLE_DIR / "Avvia_Traduttore_PDF_Debug.bat"
    bat_debug.write_text(
        '@echo off\r\n'
        'cd /d "%~dp0"\r\n'
        '"%~dp0runtime\\python.exe" "%~dp0gui_app.py"\r\n'
        'pause\r\n',
        encoding="utf-8"
    )

    # 3. Launcher Batch CLI per cartella Input/
    bat_cli = PORTABLE_DIR / "Traduci_Cartella_Input_CLI.bat"
    bat_cli.write_text(
        '@echo off\r\n'
        'cd /d "%~dp0"\r\n'
        'echo ========================================================\r\n'
        'echo   Traduzione batch dei PDF presenti nella cartella Input\r\n'
        'echo ========================================================\r\n'
        '"%~dp0runtime\\python.exe" "%~dp0translate_pdf.py" --input "%~dp0Input" --output "%~dp0Output"\r\n'
        'pause\r\n',
        encoding="utf-8"
    )

    # 4. Launcher VBScript invisibile (zero flash console al doppio click)
    vbs_gui = PORTABLE_DIR / "Avvia_Traduttore_PDF.vbs"
    vbs_gui.write_text(
        'Set WshShell = CreateObject("WScript.Shell")\r\n'
        'strPath = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)\r\n'
        'WshShell.CurrentDirectory = strPath\r\n'
        'WshShell.Run Chr(34) & strPath & "\\runtime\\pythonw.exe" & Chr(34) & " " & Chr(34) & strPath & "\\gui_app.py" & Chr(34), 0, False\r\n',
        encoding="utf-8"
    )

    # 5. File LEGGIMI.txt
    leggimi = PORTABLE_DIR / "LEGGIMI.txt"
    leggimi.write_text(
        "========================================================================\r\n"
        "           TRADUTTORE PDF OFFLINE (Inglese -> Italiano)\r\n"
        "               Pacchetto Portable per Windows 64-bit\r\n"
        "========================================================================\r\n\r\n"
        "Questo software è 100% PORTABILE e OFFLINE:\r\n"
        "- Non richiede alcuna connessione a Internet.\r\n"
        "- Non richiede l'installazione di Python né di privilegi di amministratore.\r\n"
        "- Tutti i moduli, il motore neurale CTranslate2 e il modello sono già inclusi.\r\n\r\n"
        "COME AVVIARE L'APPLICAZIONE:\r\n"
        "---------------------------\r\n"
        "1. Interfaccia Grafica (Consigliata):\r\n"
        "   - Fai doppio clic su 'Avvia_Traduttore_PDF.vbs' o 'Avvia_Traduttore_PDF.bat'\r\n\r\n"
        "2. Modalità Diagnostica / Debug:\r\n"
        "   - Fai doppio clic su 'Avvia_Traduttore_PDF_Debug.bat' per visualizzare\r\n"
        "     i messaggi di log nella console durante l'elaborazione.\r\n\r\n"
        "3. Traduzione Automatica da Riga di Comando (CLI):\r\n"
        "   - Copia i tuoi file PDF nella cartella 'Input'.\r\n"
        "   - Fai doppio clic su 'Traduci_Cartella_Input_CLI.bat'.\r\n"
        "   - Troverai i PDF tradotti nella cartella 'Output'.\r\n\r\n"
        "CARATTERISTICHE PRINCIPALI:\r\n"
        "---------------------------\r\n"
        "- Preservazione fedele di impaginazione, font originali, colori e margini.\r\n"
        "- Mantenimento al 100% di figure, diagrammi, grafici vettoriali e tabelle.\r\n"
        "- Isolamento intelligente di formule matematiche, citazioni ([1], Smith et al.)\r\n"
        "  e sezioni di bibliografia/riferimenti.\r\n"
        "- Elaborazione veloce con quantizzazione int8 ottimizzata per CPU.\r\n\r\n"
        "========================================================================\r\n",
        encoding="utf-8"
    )

    log("Launcher creati con successo.")


def step_5_create_zip():
    """Comprime la directory portable nel file ZIP finale."""
    log("=== FASE 5: Creazione archivio ZIP finale ===")
    if ZIP_OUTPUT.exists():
        ZIP_OUTPUT.unlink()

    log(f"Compressione di {PORTABLE_DIR} in {ZIP_OUTPUT}...")
    with zipfile.ZipFile(ZIP_OUTPUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for root, dirs, files in os.walk(PORTABLE_DIR):
            for file in files:
                full_path = Path(root) / file
                arcname = full_path.relative_to(DIST_DIR)
                z.write(full_path, arcname)

    size_mb = ZIP_OUTPUT.stat().st_size / (1024 * 1024)
    log(f"Archivio ZIP creato: {ZIP_OUTPUT} ({size_mb:.1f} MB)")


def main():
    log("Inizio procedura di creazione pacchetto Windows Portable...")
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    step_1_setup_runtime()
    step_2_download_wheels()
    step_3_copy_app_and_models()
    step_4_create_launchers()
    step_5_create_zip()

    log("=" * 60)
    log("PACCHETTO WINDOWS PORTABLE GENERATO CON SUCCESSO!")
    log(f"Cartella: {PORTABLE_DIR}")
    log(f"Archivio: {ZIP_OUTPUT}")
    log("=" * 60)


if __name__ == "__main__":
    main()
