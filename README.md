# Traduttore PDF — High-Fidelity Offline PDF Translator (English → Italian)

> **[Leggi in Italiano](README.it.md)** | **Platform:** Linux (Primary) & Windows / macOS | **License:** GPL-3.0-or-later

**Direct Downloads (Latest Release):**
- **[Download Complete Manual — English (PDF)](https://github.com/Castore1977/traduttore-pdf/releases/latest/download/Manual_EN.pdf)**
- **[Scarica Manuale Completo — Italiano (PDF)](https://github.com/Castore1977/traduttore-pdf/releases/latest/download/Manuale_IT.pdf)**
- **[All Release Assets (`.tar.gz`, PDFs)](https://github.com/Castore1977/traduttore-pdf/releases/latest)**

---

## What It Is

**Traduttore PDF** is a **100% offline, local, privacy-preserving** translator for scientific and technical PDF documents (**English → Italian**), preserving the original layout, figures, tables, citations, and math formulas.

### Key Highlights
- **100% Offline Neural Translation:** Uses **CTranslate2** with `Helsinki-NLP/opus-mt-en-it` quantized to **int8** — fast CPU inference, zero API keys, zero cloud uploads.
- **High-Fidelity Layout Preservation:** Uses **PyMuPDF (`fitz`)** layered redactions (`PDF_REDACT_IMAGE_NONE`) to replace only text blocks while keeping all images, vector graphics, and tables untouched, with dynamic font auto-shrinking to prevent overflow.
- **Technical Content Isolation:** Protects bibliographic citations (`[1]`, `Smith et al. (2020)`), inline/block math formulas, and `References` / `Bibliography` sections from mistranslation.
- **Desktop GUI & Scriptable CLI:** Native Tkinter desktop app (`gui_app.py`) for single-file or batch folder translation, plus CLI (`translate_pdf.py`) for automation.
- **Windows Portable Builder:** Includes `build_portable_windows.py` to package a zero-install Windows 64-bit portable `.zip` with embedded Python 3.11 + model.

---

## Documentation

Read directly on GitHub or download the complete **PDF Manuals** from the direct links at the top:

- **English:** [Installation Guide](docs/en/installation.md) · [User Guide](docs/en/user-guide.md)
- **Italiano:** [Guida all'Installazione](docs/it/installazione.md) · [Guida all'Uso](docs/it/guida-uso.md)

---

## Quick Start (Linux)

```bash
git clone https://github.com/Castore1977/traduttore-pdf.git
cd traduttore-pdf
./install.sh

# Launch Desktop GUI
.venv/bin/python gui_app.py

# Or translate via CLI
.venv/bin/python translate_pdf.py --input Input/paper.pdf --output Output/paper_it.pdf
```
*(For **Windows** setup and portable build instructions, see the [Installation Guide](docs/en/installation.md#windows-setup).)*
