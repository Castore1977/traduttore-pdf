#!/usr/bin/env python3
"""CLI per la traduzione automatica e sovrapponibile di documenti PDF da Inglese a Italiano."""

import argparse
import sys
import time
from pathlib import Path

from pdf_processor import PDFTranslatorEngine
from translator import OfflineTranslator


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Traduttore PDF Offline EN -> IT con preservazione del layout visivo e grafica vettoriale."
    )
    parser.add_argument(
        "-i",
        "--input",
        type=str,
        default=None,
        help="Cartella contenente i file PDF da tradurre (default: 'Input' o 'input').",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Cartella di destinazione per i PDF tradotti (default: 'Output').",
    )
    parser.add_argument(
        "-f",
        "--file",
        type=str,
        default=None,
        help="Traduce un singolo file PDF specifico.",
    )
    parser.add_argument(
        "--model-dir",
        type=str,
        default=None,
        help="Percorso facoltativo del modello CTranslate2 (default: 'models/opus-mt-en-it-ct2').",
    )
    parser.add_argument(
        "--device",
        type=str,
        default="cpu",
        choices=["cpu", "cuda", "auto"],
        help="Dispositivo di inferenza (default: cpu).",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=4,
        help="Numero di thread per l'inferenza CTranslate2 (default: 4).",
    )

    return parser.parse_args()


def resolve_directories(base_dir: Path, input_arg: str | None, output_arg: str | None) -> tuple[Path, Path]:
    if input_arg:
        input_dir = Path(input_arg).resolve()
    else:
        if (base_dir / "Input").exists():
            input_dir = base_dir / "Input"
        elif (base_dir / "input").exists():
            input_dir = base_dir / "input"
        else:
            input_dir = base_dir / "Input"

    if output_arg:
        output_dir = Path(output_arg).resolve()
    else:
        output_dir = base_dir / "Output"

    return input_dir, output_dir


def main() -> int:
    args = parse_args()
    base_dir = Path(__file__).resolve().parent

    print("=" * 65)
    print("   TRADUTTORE PDF OFFLINE (Inglese -> Italiano)")
    print("   Preservazione del Layout, Grafici Vettoriali e Figure")
    print("=" * 65)

    # Inizializzazione motore di traduzione
    print("\n[1/3] Caricamento del modello di traduzione...")
    t0 = time.time()
    try:
        translator = OfflineTranslator(
            model_dir=args.model_dir,
            device=args.device,
            intra_threads=args.threads,
        )
        print(f"Modello caricato in {time.time() - t0:.2f}s (dispositivo: {args.device}, thread: {args.threads})")
    except Exception as e:
        print(f"ERRORE nel caricamento del modello: {e}", file=sys.stderr)
        return 1

    engine = PDFTranslatorEngine(translator=translator)

    # Identificazione file da tradurre
    pdf_files: list[tuple[Path, Path]] = []

    if args.file:
        single_file = Path(args.file).resolve()
        if not single_file.exists():
            print(f"ERRORE: File specificato non trovato: {single_file}", file=sys.stderr)
            return 1
        _, output_dir = resolve_directories(base_dir, args.input, args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        out_file = output_dir / single_file.name
        pdf_files.append((single_file, out_file))
    else:
        input_dir, output_dir = resolve_directories(base_dir, args.input, args.output)
        input_dir.mkdir(parents=True, exist_ok=True)
        output_dir.mkdir(parents=True, exist_ok=True)

        found = sorted(input_dir.glob("*.pdf"))
        if not found:
            print(f"\nNessun file PDF trovato nella cartella: {input_dir}")
            print(f"Inserisci uno o più file PDF in '{input_dir}' e riesegui il comando.")
            return 0

        for f in found:
            pdf_files.append((f, output_dir / f.name))

        print(f"\n[2/3] Trovati {len(pdf_files)} file PDF in: {input_dir}")
        print(f"I file tradotti verranno salvati in: {output_dir}")

    # Processamento ed elaborazione
    print("\n[3/3] Inizio elaborazione documenti...")
    total_start = time.time()
    total_stats = {
        "files": len(pdf_files),
        "pages": 0,
        "blocks_translated": 0,
        "blocks_skipped_math_table": 0,
        "blocks_skipped_bib": 0,
    }

    for idx, (in_pdf, out_pdf) in enumerate(pdf_files, start=1):
        print(f"\n--- [{idx}/{len(pdf_files)}] Elaborazione: {in_pdf.name} ---")
        doc_start = time.time()

        def cli_progress(cur_page: int, tot_pages: int, message: str) -> None:
            pct = (cur_page / tot_pages) * 100 if tot_pages else 0
            sys.stdout.write(f"\r  -> [{cur_page}/{tot_pages}] ({pct:5.1f}%) {message:<45}")
            sys.stdout.flush()

        try:
            stats = engine.translate_pdf_file(
                input_path=in_pdf,
                output_path=out_pdf,
                progress_callback=cli_progress,
            )
            elapsed = time.time() - doc_start
            print(f"\n  ✓ Completato in {elapsed:.1f}s | Pagine: {stats['pages']} | Blocchi tradotti: {stats['blocks_translated']} | Formule/Tabelle protette: {stats['blocks_skipped_math_table']} | Bibliografia: {stats['blocks_skipped_bib']}")

            total_stats["pages"] += stats["pages"]
            total_stats["blocks_translated"] += stats["blocks_translated"]
            total_stats["blocks_skipped_math_table"] += stats["blocks_skipped_math_table"]
            total_stats["blocks_skipped_bib"] += stats["blocks_skipped_bib"]

        except Exception as e:
            print(f"\n  ✗ ERRORE durante la traduzione di {in_pdf.name}: {e}", file=sys.stderr)

    total_time = time.time() - total_start
    print("\n" + "=" * 65)
    print("   RIEPILOGO FINALE")
    print("=" * 65)
    print(f"File elaborati:                {total_stats['files']}")
    print(f"Pagine totali:                 {total_stats['pages']}")
    print(f"Blocchi tradotti:              {total_stats['blocks_translated']}")
    print(f"Formule/Tabelle protette:      {total_stats['blocks_skipped_math_table']}")
    print(f"Riferimenti/Biblio protetti:   {total_stats['blocks_skipped_bib']}")
    print(f"Tempo totale trascorso:        {total_time:.2f}s")
    print("=" * 65)

    return 0


if __name__ == "__main__":
    sys.exit(main())
