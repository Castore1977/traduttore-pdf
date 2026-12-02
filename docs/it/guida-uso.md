# Guida all'Uso — Traduttore PDF

Questa guida illustra come tradurre documenti PDF scientifici e tecnici da **Inglese a Italiano** tramite interfaccia grafica desktop (GUI), riga di comando (CLI) o pacchetto Windows Portable.

---

## 1. Uso da Interfaccia Grafica (GUI Desktop)

```bash
.venv/bin/python gui_app.py
```
Nella finestra grafica:
1. Scegli la modalità **File Singolo** oppure **Intera Cartella (Batch)**.
2. Seleziona il file o la cartella di input e la destinazione di output.
3. Clicca su **Avvia Traduzione** e segui l'avanzamento pagina per pagina in tempo reale.

---

## 2. Uso da Riga di Comando (CLI)

### Traduzione di un singolo PDF
```bash
.venv/bin/python translate_pdf.py --input "Input/documento.pdf" --output "Output/documento_it.pdf"
```

### Traduzione batch di una cartella
```bash
.venv/bin/python translate_pdf.py --input "./Input" --output "./Output"
```

### Parametri opzionali
- `--model-dir /percorso/modello`: percorso personalizzato del modello CTranslate2 (default: `./models/opus-mt-en-it-ct2`).
- `--threads 4`: numero di thread CPU dedicati all'inferenza CTranslate2.
- `--no-skip-refs`: traduce anche le sezioni bibliografiche (`References` / `Bibliography`), normalmente preservate in lingua originale.

---

## 3. Come Funziona la Preservazione del Layout

1. **Analisi dei Blocchi (`PyMuPDF`):** estrae testo, font, dimensioni, colori RGB e coordinate esatte di ogni blocco.
2. **Isolamento Tecnico:** protegge citazioni (`[1]`, `Smith et al. (2020)`), formule matematiche inline/blocco e bibliografia prima di inviare le frasi al modello neurale.
3. **Redaction Selettiva:** rimuove solo lo strato testuale inglese (`PDF_REDACT_IMAGE_NONE`), mantenendo intatte figure, grafici e tracciati vettoriali.
4. **Adattamento Dinamico (*Auto-Shrinking*):** poiché l'italiano è mediamente più lungo del 15–25% rispetto all'inglese, il motore riduce automaticamente la dimensione del font quando necessario affinché il testo resti sempre dentro il box originale.
