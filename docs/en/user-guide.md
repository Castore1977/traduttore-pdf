# User Guide — Traduttore PDF

This guide covers translating scientific and technical PDF documents from **English to Italian** via the desktop GUI, command-line interface (CLI), or Windows Portable package.

---

## 1. Desktop GUI Usage

```bash
.venv/bin/python gui_app.py
```
In the desktop window:
1. Choose **Single File** or **Batch Folder** mode.
2. Select your input file/folder and output destination.
3. Click **Start Translation** to monitor page-by-page progress in real time.

---

## 2. Command-Line Usage (CLI)

### Translate a single PDF
```bash
.venv/bin/python translate_pdf.py --input "Input/document.pdf" --output "Output/document_it.pdf"
```

### Batch-translate a folder
```bash
.venv/bin/python translate_pdf.py --input "./Input" --output "./Output"
```

### Optional flags
- `--model-dir /path/to/model`: custom CTranslate2 model directory (default: `./models/opus-mt-en-it-ct2`).
- `--threads 4`: number of CPU threads for CTranslate2 inference.
- `--no-skip-refs`: also translate `References` / `Bibliography` sections (preserved in English by default).

---

## 3. How Layout Preservation Works

1. **Block Analysis (`PyMuPDF`):** Extracts text, font family, size, RGB color, and exact bounding boxes for every block.
2. **Technical Isolation:** Shields citations (`[1]`, `Smith et al. (2020)`), inline/block math formulas, and bibliographies from neural mistranslation.
3. **Layered Redaction:** Removes only the English text layer (`PDF_REDACT_IMAGE_NONE`), leaving images, charts, and vector drawings completely intact.
4. **Dynamic Font Auto-Shrinking:** Because Italian translations are typically 15–25% longer than English, the renderer dynamically scales down font sizes when needed so translated text always fits neatly inside the original bounding box.
