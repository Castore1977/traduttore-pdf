# Installation Guide — Traduttore PDF

This guide explains how to install **Traduttore PDF** on **Linux** (primary platform), **macOS**, and **Windows**, and how to download/convert the offline `opus-mt-en-it` neural translation model to CTranslate2 `int8`.

---

## 1. System Requirements

- **Python 3.10 / 3.11** (**3.11** recommended)
- **Tkinter** *(only required for the desktop GUI `gui_app.py`; CLI works headless)*
- **Internet connection only during initial setup** to download `Helsinki-NLP/opus-mt-en-it` from Hugging Face (~90 MB converted). Once installed, translation runs **100% offline**.

---

## 2. Linux Setup (Recommended)

### System dependencies for Desktop GUI (Tkinter)
- **Arch / CachyOS:** `sudo pacman -S --needed python tk`
- **Debian / Ubuntu:** `sudo apt install -y python3.11 python3.11-venv python3-tk`
- **Fedora:** `sudo dnf install -y python3.11 python3-tkinter`

### Clone and run installer
```bash
git clone https://github.com/Castore1977/traduttore-pdf.git
cd traduttore-pdf
./install.sh
```

The `./install.sh` script will:
1. Create `.venv` and install all dependencies from `requirements.txt` (`PyMuPDF`, `ctranslate2`, `sentencepiece`, `huggingface_hub`).
2. Run `setup_model.py` to download and convert the offline model into `models/opus-mt-en-it-ct2/`.

---

## 3. Windows Setup

Open **PowerShell**:
```powershell
git clone https://github.com/Castore1977/traduttore-pdf.git
cd traduttore-pdf
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python setup_model.py
```

### Building the Windows 64-bit Portable Package
To build a standalone `.zip` with embedded Python 3.11 + wheels + offline model:
```bash
.venv/bin/python build_portable_windows.py
```
The output archive is generated at `dist/TraduttorePDF_Windows_Portable.zip`.

---

## 4. Uninstalling

To remove `.venv`, the downloaded model (`models/`), and caches while keeping your PDFs in `Input/` and `Output/`:
```bash
./uninstall.sh
```
