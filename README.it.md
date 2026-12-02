# Traduttore PDF — Traduttore PDF Offline ad Alta Fedeltà (Inglese → Italiano)

> **[Read in English](README.md)** | **Piattaforma:** Linux (Principale) & Windows / macOS | **Licenza:** GPL-3.0-or-later

**Download Diretti (Ultima Release):**
- **[Scarica Manuale Completo — Italiano (PDF)](https://github.com/Castore1977/traduttore-pdf/releases/latest/download/Manuale_IT.pdf)**
- **[Download Complete Manual — English (PDF)](https://github.com/Castore1977/traduttore-pdf/releases/latest/download/Manual_EN.pdf)**
- **[Tutti i file della Release (`.tar.gz`, PDF)](https://github.com/Castore1977/traduttore-pdf/releases/latest)**

---

## Cos'è Traduttore PDF

**Traduttore PDF** è un traduttore **100% offline, locale e privato** per documenti PDF scientifici e tecnici (**Inglese → Italiano**), progettato per preservare fedelmente impaginazione, figure, tabelle, citazioni e formule matematiche.

### Punti di Forza
- **Traduzione Neurale 100% Offline:** Basato su **CTranslate2** con modello `Helsinki-NLP/opus-mt-en-it` quantizzato in **int8** — veloce anche su CPU, zero chiavi API, nessun dato inviato al cloud.
- **Preservazione Grafica e Layout:** Utilizza **PyMuPDF (`fitz`)** con redaction selettiva (`PDF_REDACT_IMAGE_NONE`) per sostituire solo i blocchi di testo mantenendo intatte immagini, vettori e tabelle, con *auto-shrinking* dinamico del font per evitare overflow.
- **Isolamento Contenuti Tecnici:** Protegge citazioni bibliografiche (`[1]`, `Smith et al. (2020)`), formule matematiche e sezioni `References` / `Bibliography`.
- **GUI Desktop e CLI Scriptabile:** Interfaccia grafica Tkinter (`gui_app.py`) per file singolo o cartella batch, più CLI (`translate_pdf.py`) per automazione.
- **Builder Windows Portable:** Include `build_portable_windows.py` per generare un pacchetto Windows 64-bit portable `.zip` pronto all'uso.

---

## Documentazione

Puoi leggere le guide qui su GitHub oppure scaricare i **Manuali PDF completi** dai link diretti in cima alla pagina:

- **Italiano:** [Guida all'Installazione](docs/it/installazione.md) · [Guida all'Uso](docs/it/guida-uso.md)
- **English:** [Installation Guide](docs/en/installation.md) · [User Guide](docs/en/user-guide.md)

---

## Avvio Rapido (Linux)

```bash
git clone https://github.com/Castore1977/traduttore-pdf.git
cd traduttore-pdf
./install.sh

# Avvia interfaccia grafica desktop
.venv/bin/python gui_app.py

# Oppure traduci da riga di comando
.venv/bin/python translate_pdf.py --input Input/paper.pdf --output Output/paper_it.pdf
```
*(Per le istruzioni su **Windows** e il pacchetto portable, consulta la [Guida all'Installazione](docs/it/installazione.md#installazione-su-windows).)*
