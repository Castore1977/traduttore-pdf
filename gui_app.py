#!/usr/bin/env python3
"""
gui_app.py - Interfaccia Grafica Desktop per il Traduttore PDF Offline (EN -> IT)
Supporta Windows e Linux con tkinter / ttk e architettura multi-thread thread-safe.
"""

import sys
import os
import queue
import threading
import subprocess
import argparse
from pathlib import Path

# Verifica headless/pre-flight rapido prima di avviare l'eventuale display
if "--check-gui" in sys.argv or "--version" in sys.argv:
    try:
        from pdf_processor import PDFTranslatorEngine
        from translator import OfflineTranslator
        
        # Test import tkinter senza bloccare se su server headless privo di libtk8.6
        tk_available = False
        try:
            import tkinter
            tk_available = True
        except Exception as tk_err:
            pass

        print(f"GUI_OK: Moduli core PDF e traduttore verificati. Tkinter disponibile: {tk_available}")
        sys.exit(0)
    except Exception as exc:
        print(f"GUI_ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pdf_processor import PDFTranslatorEngine
from translator import OfflineTranslator


class PDFTranslatorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Traduttore PDF Offline (Inglese -> Italiano)")
        self.root.minsize(780, 560)
        self.root.geometry("820, 620")

        # Coda per messaggi di log e avanzamento thread-safe
        self.msg_queue = queue.Queue()
        self.worker_thread = None
        self.stop_requested = threading.Event()
        self.engine = None

        # Cartella base di esecuzione (gestione anche per eseguibile PyInstaller)
        if getattr(sys, "frozen", False):
            self.base_dir = Path(sys.executable).parent
        else:
            self.base_dir = Path(__file__).resolve().parent

        # Cartelle predefinite
        default_input = self.base_dir / "Input"
        if not default_input.exists():
            default_input_alt = self.base_dir / "input"
            if default_input_alt.exists():
                default_input = default_input_alt

        default_output = self.base_dir / "Output"

        self.input_dir_var = tk.StringVar(value=str(default_input))
        self.output_dir_var = tk.StringVar(value=str(default_output))
        self.status_var = tk.StringVar(value="Pronto")
        self.percent_var = tk.StringVar(value="0%")

        self._setup_style()
        self._build_ui()
        self._refresh_file_list()

        # Avvio del polling periodico della coda Tkinter
        self.root.after(100, self._process_queue)

    def _setup_style(self):
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except Exception:
            pass
        self.style.configure("TLabel", font=("Helvetica", 10))
        self.style.configure("TButton", font=("Helvetica", 10))
        self.style.configure("Header.TLabel", font=("Helvetica", 11, "bold"))
        self.style.configure("Status.TLabel", font=("Helvetica", 10, "italic"))

    def _build_ui(self):
        # Frame principale con padding
        main_frame = ttk.Frame(self.root, padding="12 12 12 12")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 1. Sezione Cartelle (Input / Output)
        dir_frame = ttk.LabelFrame(main_frame, text=" Cartelle di Lavoro ", padding="10 8 10 8")
        dir_frame.pack(fill=tk.X, pady=(0, 10))

        # Riga Input
        lbl_in = ttk.Label(dir_frame, text="Cartella Input (PDF EN):")
        lbl_in.grid(row=0, column=0, sticky=tk.W, pady=4)
        self.entry_in = ttk.Entry(dir_frame, textvariable=self.input_dir_var)
        self.entry_in.grid(row=0, column=1, sticky=tk.EW, padx=8, pady=4)
        btn_browse_in = ttk.Button(dir_frame, text="Sfoglia...", command=self._browse_input)
        btn_browse_in.grid(row=0, column=2, padx=2, pady=4)

        # Riga Output
        lbl_out = ttk.Label(dir_frame, text="Cartella Output (PDF IT):")
        lbl_out.grid(row=1, column=0, sticky=tk.W, pady=4)
        self.entry_out = ttk.Entry(dir_frame, textvariable=self.output_dir_var)
        self.entry_out.grid(row=1, column=1, sticky=tk.EW, padx=8, pady=4)
        btn_browse_out = ttk.Button(dir_frame, text="Sfoglia...", command=self._browse_output)
        btn_browse_out.grid(row=1, column=2, padx=2, pady=4)

        dir_frame.columnconfigure(1, weight=1)

        # 2. Sezione File Rilevati e Controlli Azione
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=(0, 10))

        self.lbl_files = ttk.Label(action_frame, text="File rilevati: 0 file PDF", style="Header.TLabel")
        self.lbl_files.pack(side=tk.LEFT, pady=4)

        btn_refresh = ttk.Button(action_frame, text="Aggiorna Elenco", command=self._refresh_file_list)
        btn_refresh.pack(side=tk.LEFT, padx=12, pady=4)

        self.btn_open_out = ttk.Button(action_frame, text="Apri Cartella Output", command=self._open_output_folder)
        self.btn_open_out.pack(side=tk.RIGHT, padx=4, pady=4)

        self.btn_stop = ttk.Button(action_frame, text="Interrompi", command=self._request_stop, state=tk.DISABLED)
        self.btn_stop.pack(side=tk.RIGHT, padx=4, pady=4)

        self.btn_start = ttk.Button(action_frame, text="Avvia Traduzione (EN -> IT)", command=self._start_translation)
        self.btn_start.pack(side=tk.RIGHT, padx=4, pady=4)

        # 3. Sezione Barra di Avanzamento e Stato
        progress_frame = ttk.Frame(main_frame)
        progress_frame.pack(fill=tk.X, pady=(0, 10))

        self.progressbar = ttk.Progressbar(progress_frame, orient=tk.HORIZONTAL, mode="determinate")
        self.progressbar.pack(fill=tk.X, side=tk.TOP, pady=(0, 4))

        status_subframe = ttk.Frame(progress_frame)
        status_subframe.pack(fill=tk.X)

        self.lbl_status = ttk.Label(status_subframe, textvariable=self.status_var, style="Status.TLabel")
        self.lbl_status.pack(side=tk.LEFT)

        self.lbl_percent = ttk.Label(status_subframe, textvariable=self.percent_var, font=("Helvetica", 10, "bold"))
        self.lbl_percent.pack(side=tk.RIGHT)

        # 4. Log Operazioni in Tempo Reale
        log_frame = ttk.LabelFrame(main_frame, text=" Registro Operazioni ", padding="8 8 8 8")
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, font=("Courier", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)

    def _log(self, text):
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)

    def _browse_input(self):
        selected = filedialog.askdirectory(initialdir=self.input_dir_var.get(), title="Seleziona Cartella Input")
        if selected:
            self.input_dir_var.set(selected)
            self._refresh_file_list()

    def _browse_output(self):
        selected = filedialog.askdirectory(initialdir=self.output_dir_var.get(), title="Seleziona Cartella Output")
        if selected:
            self.output_dir_var.set(selected)

    def _refresh_file_list(self):
        in_path = Path(self.input_dir_var.get())
        if in_path.is_dir():
            pdfs = sorted([p for p in in_path.glob("*.pdf") if not p.name.startswith("._")])
            count = len(pdfs)
            self.lbl_files.config(text=f"File rilevati: {count} PDF in coda")
            self._log(f"[INFO] Scansione: {count} file PDF trovati in '{in_path}'.")
        else:
            self.lbl_files.config(text="Cartella Input non valida o non esistente")

    def _open_output_folder(self):
        out_path = Path(self.output_dir_var.get())
        out_path.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform.startswith("win"):
                os.startfile(str(out_path))
            elif sys.platform.startswith("darwin"):
                subprocess.Popen(["open", str(out_path)])
            else:
                subprocess.Popen(["xdg-open", str(out_path)])
        except Exception as e:
            messagebox.showerror("Errore", f"Impossibile aprire la cartella:\n{e}")

    def _request_stop(self):
        if self.worker_thread and self.worker_thread.is_alive():
            self.stop_requested.set()
            self.status_var.set("Interruzione richiesta in corso...")
            self.btn_stop.config(state=tk.DISABLED)
            self._log("[AVVISO] Richiesta di interruzione inviata. Attendere il completamento del blocco corrente...")

    def _start_translation(self):
        in_path = Path(self.input_dir_var.get())
        out_path = Path(self.output_dir_var.get())

        if not in_path.is_dir():
            messagebox.showwarning("Attenzione", "La cartella di Input specificata non esiste!")
            return

        pdf_files = sorted([p for p in in_path.glob("*.pdf") if not p.name.startswith("._")])
        if not pdf_files:
            messagebox.showinfo("Nessun PDF", "Nessun file PDF trovato nella cartella di Input.")
            return

        out_path.mkdir(parents=True, exist_ok=True)

        self.btn_start.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL)
        self.entry_in.config(state=tk.DISABLED)
        self.entry_out.config(state=tk.DISABLED)
        self.progressbar["value"] = 0
        self.percent_var.set("0%")
        self.stop_requested.clear()

        self.worker_thread = threading.Thread(
            target=self._run_batch,
            args=(pdf_files, out_path),
            daemon=True
        )
        self.worker_thread.start()

    def _run_batch(self, pdf_files, out_dir):
        total_files = len(pdf_files)
        self.msg_queue.put(("STATUS", "Caricamento modello neurale offline..."))
        self.msg_queue.put(("LOG", f"Inizio traduzione di {total_files} file PDF."))

        try:
            if self.engine is None:
                self.engine = PDFTranslatorEngine(
                    log_callback=lambda msg: self.msg_queue.put(("LOG", msg))
                )

            for idx, pdf_path in enumerate(pdf_files, start=1):
                if self.stop_requested.is_set():
                    self.msg_queue.put(("LOG", "[INTERROTTO] Elaborazione interrotta dall'utente."))
                    break

                out_pdf = out_dir / f"{pdf_path.stem}_IT{pdf_path.suffix}"
                self.msg_queue.put(("STATUS", f"Traduzione file {idx}/{total_files}: {pdf_path.name}"))

                def page_progress(current, total):
                    sub_fraction = current / max(total, 1)
                    overall_fraction = ((idx - 1) + sub_fraction) / total_files
                    overall_pct = int(overall_fraction * 100)
                    self.msg_queue.put(("PROGRESS", (overall_pct, f"File {idx}/{total_files} - Pagina {current}/{total}")))

                self.engine.translate_pdf_file(pdf_path, out_pdf, progress_callback=page_progress)

            if not self.stop_requested.is_set():
                self.msg_queue.put(("PROGRESS", (100, "Completato con successo!")))
                self.msg_queue.put(("STATUS", "Tutte le traduzioni completate con successo!"))
                self.msg_queue.put(("DONE", True))
            else:
                self.msg_queue.put(("STATUS", "Processo interrotto dall'utente."))
                self.msg_queue.put(("DONE", False))

        except Exception as exc:
            self.msg_queue.put(("LOG", f"[ERRORE CRITICO] {exc}"))
            self.msg_queue.put(("STATUS", f"Errore: {exc}"))
            self.msg_queue.put(("DONE", False))

    def _process_queue(self):
        try:
            while True:
                msg_type, payload = self.msg_queue.get_nowait()
                if msg_type == "LOG":
                    self._log(payload)
                elif msg_type == "STATUS":
                    self.status_var.set(payload)
                elif msg_type == "PROGRESS":
                    pct, label_text = payload
                    self.progressbar["value"] = pct
                    self.percent_var.set(f"{pct}%")
                    if label_text:
                        self.status_var.set(label_text)
                elif msg_type == "DONE":
                    self.btn_start.config(state=tk.NORMAL)
                    self.btn_stop.config(state=tk.DISABLED)
                    self.entry_in.config(state=tk.NORMAL)
                    self.entry_out.config(state=tk.NORMAL)
                    if payload:
                        messagebox.showinfo("Completato", "Traduzione di tutti i PDF terminata con successo!")
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self._process_queue)


def main():
    root = tk.Tk()
    app = PDFTranslatorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
