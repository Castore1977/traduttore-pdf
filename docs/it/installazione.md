# Guida all'Installazione — Traduttore PDF

Questa guida descrive come installare **Traduttore PDF** su **Linux** (piattaforma principale), **macOS** e **Windows**, e come scaricare/convertire il modello neurale offline `opus-mt-en-it` in formato CTranslate2 `int8`.

---

## 1. Requisiti di Sistema

- **Python 3.10 / 3.11** (consigliato **3.11**)
- **Tkinter** *(necessario solo per la GUI desktop `gui_app.py`; la CLI funziona senza GUI)*
- **Connessione internet solo al primo setup** per scaricare `Helsinki-NLP/opus-mt-en-it` da Hugging Face (~90 MB convertito). Dopo il setup funziona **100% offline**.

---

## 2. Installazione su Linux (Consigliata)

### Dipendenze di sistema per la GUI (Tkinter)
- **Arch / CachyOS:** `sudo pacman -S --needed python tk`
- **Debian / Ubuntu:** `sudo apt install -y python3.11 python3.11-venv python3-tk`
- **Fedora:** `sudo dnf install -y python3.11 python3-tkinter`

### Clonazione e installazione automatica
```bash
git clone https://github.com/Castore1977/traduttore-pdf.git
cd traduttore-pdf
./install.sh
```

Lo script `./install.sh`:
1. Crea l'ambiente virtuale `.venv` e installa le dipendenze da `requirements.txt` (`PyMuPDF`, `ctranslate2`, `sentencepiece`, `huggingface_hub`).
2. Esegue `setup_model.py` per scaricare e convertire automaticamente il modello in `models/opus-mt-en-it-ct2/`.

---

## 3. Installazione su Windows

Apri **PowerShell**:
```powershell
git clone https://github.com/Castore1977/traduttore-pdf.git
cd traduttore-pdf
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python setup_model.py
```

### Generare il Pacchetto Windows 64-bit Portable
Per creare un archivio `.zip` standalone con Python 3.11 embedded + dipendenze + modello offline:
```bash
.venv/bin/python build_portable_windows.py
```
L'archivio finale viene creato in `dist/TraduttorePDF_Windows_Portable.zip`.

---

## 4. Disinstallazione

Per rimuovere `.venv`, il modello scaricato (`models/`) e le cache lasciando intatti i tuoi PDF in `Input/` e `Output/`:
```bash
./uninstall.sh
```
