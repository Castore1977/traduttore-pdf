#!/usr/bin/env python3
"""Motore di elaborazione e traduzione PDF sovrapponibile basato su PyMuPDF."""

import re
import sys
import unicodedata
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple, Union

import fitz  # PyMuPDF

from translator import OfflineTranslator


# Font matematici tipici di LaTeX / TeX / PDF scientifici
MATH_FONT_PATTERNS = (
    "cmmi",
    "cmsy",
    "cmex",
    "msam",
    "msbm",
    "mtmi",
    "mtsy",
    "symbol",
    "math",
    "eufm",
    "wasy",
)

# Pattern per didascalie di figure e tabelle da tradurre sempre
CAPTION_REGEX = re.compile(r"^(?:Figure|Fig\.|Table)\s*\d+[:\.]", re.IGNORECASE)

# Pattern per titoli di sezioni bibliografiche
BIBLIOGRAPHY_TITLE_REGEX = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?\s*)?(?:References|Bibliography|Works\s+Cited|Literature\s+Cited)\s*$",
    re.IGNORECASE,
)

# Pattern per titoli post-bibliografia (appendici, ringraziamenti, ecc.)
POST_BIBLIOGRAPHY_REGEX = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?\s*)?(?:Appendix|Appendices|Supplementary\s+Material|Visualizations?|Author\s+Contributions|Acknowledgements?|Acknowledgments?)\b",
    re.IGNORECASE,
)

# Pattern per singole voci bibliografiche numerate [1] Smith et al., 2017
BIB_ENTRY_REGEX = re.compile(r"^\[\d+\]\s+[A-Z]")
YEAR_REGEX = re.compile(r"\b(19|20)\d{2}\b")


def int_to_rgb(color_int: int) -> Tuple[float, float, float]:
    """Converte un colore intero sRGB PyMuPDF in tupla (r, g, b) con valori in [0.0, 1.0]."""
    r = ((color_int >> 16) & 255) / 255.0
    g = ((color_int >> 8) & 255) / 255.0
    b = (color_int & 255) / 255.0
    # Se è un colore estremamente scuro, forza nero pieno per massima nitidezza
    if r < 0.12 and g < 0.12 and b < 0.12:
        return (0.0, 0.0, 0.0)
    return (r, g, b)


def choose_pdf_font(orig_font: str) -> str:
    """Sceglie il font standard PDF più fedele allo stile e alla tipologia del font originale."""
    f_lower = (orig_font or "").lower()
    is_bold = any(k in f_lower for k in ("bold", "medi", "cmbx", "black", "heavy", "demi"))
    is_italic = any(k in f_lower for k in ("ital", "obl", "cmti", "slanted"))
    is_sans = any(k in f_lower for k in ("sans", "helv", "arial", "sf", "verdana"))

    if is_sans:
        if is_bold and is_italic:
            return "hebi"
        elif is_bold:
            return "hebo"
        elif is_italic:
            return "heit"
        else:
            return "helv"
    else:
        if is_bold and is_italic:
            return "tibi"
        elif is_bold:
            return "tibo"
        elif is_italic:
            return "tiit"
        else:
            return "tiro"


def clean_and_join_lines(lines: List[dict]) -> str:
    """Unisce le righe di un blocco gestendo la sillabazione (hyphenation) e normalizzando gli spazi."""
    line_texts = []
    for line in lines:
        raw = "".join(span.get("text", "") for span in line.get("spans", []))
        if raw.strip():
            line_texts.append(raw.strip())

    if not line_texts:
        return ""

    joined = ""
    for idx, lt in enumerate(line_texts):
        if idx == 0:
            joined = lt
            continue

        # Gestione trattino a fine riga precedente (es. "atten-" + "tion" -> "attention")
        if joined.endswith("-") and len(joined) >= 2 and joined[-2].isalpha() and lt[0].isalpha():
            joined = joined[:-1] + lt
        else:
            joined += " " + lt

    # Normalizza ligature LaTeX e simboli Unicode fuori da Latin-1/WinAnsi per evitare '?' nei font base PDF
    replacements = {
        "\u2217": "*",
        "\u2020": "+",
        "\u2021": "++",
        "\u2212": "-",
        "\u223c": "~",
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
    }
    for k, v in replacements.items():
        joined = joined.replace(k, v)

    # Normalizza spazi multipli
    joined = re.sub(r"\s+", " ", joined).strip()
    return joined


class PDFTranslatorEngine:
    """Motore di traduzione PDF che preserva layout, grafica vettoriale e immagini."""

    def __init__(
        self,
        translator: Optional[OfflineTranslator] = None,
        log_callback: Optional[Callable[[str], None]] = None,
    ):
        if translator is None:
            self.translator = OfflineTranslator()
        else:
            self.translator = translator

        self.log_callback = log_callback

    def _log(self, message: str) -> None:
        if self.log_callback:
            self.log_callback(message)
        else:
            print(message)

    def _collect_diagram_and_image_rects(self, page: fitz.Page) -> Tuple[List[fitz.Rect], List[fitz.Rect]]:
        """Raccoglie i rettangoli di immagini e identifica le aree con disegni vettoriali/diagrammi."""
        image_rects: List[fitz.Rect] = []
        try:
            for img in page.get_images(full=True):
                xref = img[0]
                for r in page.get_image_rects(xref):
                    image_rects.append(r)
        except Exception:
            pass

        # Disegni vettoriali
        drawings = page.get_drawings()
        diagram_clusters: List[fitz.Rect] = []

        if len(drawings) >= 6:
            # Clusterizza disegni ravvicinati
            rects = [fitz.Rect(d["rect"]) for d in drawings if "rect" in d and fitz.Rect(d["rect"]).is_valid]
            # Unisci i rettangoli se sono vicini (entro 15 punti)
            current_cluster: Optional[fitz.Rect] = None
            for r in rects:
                if r.width < 1.0 and r.height < 1.0:
                    continue
                # Se è una linea separatoria a tutta larghezza (es. bordo superiore/inferiore), ignorala
                if r.width > page.rect.width * 0.8 and r.height < 3.0:
                    continue

                if current_cluster is None:
                    current_cluster = fitz.Rect(r)
                else:
                    expanded = fitz.Rect(current_cluster.x0 - 15, current_cluster.y0 - 15, current_cluster.x1 + 15, current_cluster.y1 + 15)
                    if expanded.intersects(r):
                        current_cluster = current_cluster.include_rect(r)
                    else:
                        if current_cluster.width > 30 and current_cluster.height > 30:
                            diagram_clusters.append(current_cluster)
                        current_cluster = fitz.Rect(r)

            if current_cluster is not None and current_cluster.width > 30 and current_cluster.height > 30:
                diagram_clusters.append(current_cluster)

        return image_rects, diagram_clusters

    def _collect_table_rects(self, page: fitz.Page) -> List[fitz.Rect]:
        """Rileva le tabelle nella pagina per proteggere dati e celle numeriche."""
        table_rects: List[fitz.Rect] = []
        try:
            tabs = page.find_tables()
            if tabs and hasattr(tabs, "tables"):
                for t in tabs.tables:
                    table_rects.append(fitz.Rect(t.bbox))
        except Exception:
            pass
        return table_rects

    def _is_math_or_formula(self, block: dict, clean_text: str) -> bool:
        """Determina con precisione se un blocco contiene formule matematiche o equazioni."""
        lines = block.get("lines", [])
        spans = [s for l in lines for s in l.get("spans", [])]
        if not spans:
            return False

        total_chars = sum(len(s.get("text", "")) for s in spans)
        if total_chars == 0:
            return False

        # Analisi font matematici
        math_chars = 0
        cmsy_only = True
        for s in spans:
            f_lower = (s.get("font") or "").lower()
            t = s.get("text", "")
            if any(p in f_lower for p in MATH_FONT_PATTERNS):
                math_chars += len(t)
                if "cmsy" not in f_lower:
                    cmsy_only = False

        math_ratio = math_chars / total_chars

        # Se > 22% caratteri sono in font matematico
        if math_ratio > 0.22:
            # Eccezione: paragrafo lungo discorsivo dove CMSY è usato solo per 1-2 simboli o bullet
            if cmsy_only and math_chars <= 4 and total_chars > 120:
                pass
            else:
                return True

        # Riconoscimento equazioni isolate numerate: es. termine con "(1)" o "(12)" e testo < 150 caratteri
        if re.search(r"\(\d+\)\s*$", clean_text) and len(clean_text) < 150:
            return True

        # Riconoscimento pattern matematici tipici
        math_keywords = ("softmax(", "\\sum", "\\int", "\\prod", "√", "argmax", "argmin")
        has_keyword = any(kw in clean_text for kw in math_keywords)

        # Rapporto caratteri operatori
        operator_chars = len(re.findall(r"[=+\-*/^_<>≤≥±·∑∫√∏]", clean_text))
        op_ratio = operator_chars / len(clean_text) if clean_text else 0

        if has_keyword or (op_ratio > 0.18 and len(clean_text) < 200 and "=" in clean_text):
            return True

        return False

    def _is_table_cell_or_chart_label(
        self,
        block_rect: fitz.Rect,
        clean_text: str,
        table_rects: List[fitz.Rect],
        image_rects: List[fitz.Rect],
        diagram_clusters: List[fitz.Rect],
    ) -> bool:
        """Determina se un blocco appartiene a una tabella o a un'etichetta interna a un diagramma."""
        # Non scartare se è una didascalia (Figure X: / Table X:)
        if CAPTION_REGEX.match(clean_text):
            return False

        # 1. Cade dentro una tabella riconosciuta
        for tr in table_rects:
            if tr.contains(block_rect) or (block_rect.intersects(tr) and not clean_text.startswith("Table")):
                return True

        # 2. Cade dentro un'immagine o cluster di diagramma vettoriale ed è breve (< 8 parole)
        word_count = len(clean_text.split())
        if word_count < 8:
            for ir in image_rects:
                if ir.contains(block_rect) or block_rect.intersects(ir):
                    return True
            for dc in diagram_clusters:
                if dc.contains(block_rect) or block_rect.intersects(dc):
                    return True

        # 3. Densità numerica/dati da tabella (es. righe di valori con > 25% cifre e punteggiatura numerica)
        if len(clean_text) > 6:
            digits_and_num_punct = len(re.findall(r"[0-9\.,%±·/]", clean_text))
            if (digits_and_num_punct / len(clean_text)) > 0.25 and word_count < 25:
                return True

        return False

    def _is_first_page_meta(self, page_idx: int, block_rect: fitz.Rect, clean_text: str, page_height: float) -> bool:
        """Rileva metadati degli autori, affiliazioni ed email nella prima pagina."""
        if page_idx != 0:
            return False

        # Email
        if "@" in clean_text:
            return True

        # Autori e affiliazioni nella parte alta della prima pagina (tra y=180 e y=320 per un paper standard)
        if block_rect.y0 < (page_height * 0.40) and block_rect.y1 > 170:
            author_markers = ("∗", "†", "‡", "Google Brain", "Google Research", "University", "Department", "Laboratory")
            if any(m in clean_text for m in author_markers):
                return True

        return False

    def _split_mixed_block(self, block: dict) -> List[dict]:
        """Separa un blocco misto in cui la prima riga è un titolo con font più grande o grassetto."""
        lines = block.get("lines", [])
        if len(lines) < 2:
            return [block]

        first_line = lines[0]
        other_lines = lines[1:]

        first_spans = first_line.get("spans", [])
        other_spans = [s for l in other_lines for s in l.get("spans", [])]

        if not first_spans or not other_spans:
            return [block]

        first_size = max(s.get("size", 0) for s in first_spans)
        avg_other_size = sum(s.get("size", 0) for s in other_spans) / len(other_spans)

        first_font = (first_spans[0].get("font") or "").lower()
        first_is_bold = any(k in first_font for k in ("bold", "medi", "cmbx"))

        other_font = (other_spans[0].get("font") or "").lower()
        other_is_bold = any(k in other_font for k in ("bold", "medi", "cmbx"))

        # Condizione di split: prima riga visibilmente più grande (>= 1.2 pt) o titolo in grassetto seguito da corpo normale
        # MA SOLO se la prima riga è davvero una riga separata sopra le altre (non un'intestazione inline "Encoder: The encoder...")
        rect_first = fitz.Rect(first_line["bbox"])
        rect_other = fitz.Rect(other_lines[0]["bbox"])
        for l in other_lines[1:]:
            rect_other = rect_other.include_rect(fitz.Rect(l["bbox"]))

        is_separate_line_above = (other_lines[0]["bbox"][1] >= first_line["bbox"][3] - 2.5) and not rect_first.intersects(rect_other)
        delta_size = first_size - avg_other_size
        should_split = is_separate_line_above and (
            (delta_size >= 1.2) or (first_is_bold and not other_is_bold and len(first_spans) <= 3)
        )

        if should_split:
            b1 = {
                "type": 0,
                "bbox": tuple(rect_first),
                "lines": [first_line],
            }
            b2 = {
                "type": 0,
                "bbox": tuple(rect_other),
                "lines": other_lines,
            }
            return [b1, b2]

        return [block]

    def _find_best_fitting_fontsize_and_rect(
        self,
        scratch_page: fitz.Page,
        orig_rect: fitz.Rect,
        text: str,
        orig_fontsize: float,
        fontname: str,
        align: int,
        max_y1: float,
    ) -> Tuple[float, fitz.Rect]:
        """Trova il fontsize ottimale e l'eventuale estensione verticale per far rientrare il testo tradotto."""
        base_rect = fitz.Rect(orig_rect.x0, orig_rect.y0 - 1.0, orig_rect.x1 + 2.0, orig_rect.y1 + 2.0)

        # 1. Prova prima a ridurre il font a step di 0.25 pt
        fs = orig_fontsize
        min_fs_phase1 = max(5.0, orig_fontsize * 0.72)
        while fs >= min_fs_phase1:
            rc = scratch_page.insert_textbox(base_rect, text, fontsize=fs, fontname=fontname, align=align)
            if rc >= 0:
                return fs, base_rect
            fs -= 0.25

        # 2. Se ancora non entra, allarga leggermente l'altezza verso il basso (se c'è margine) mantenendo font leggibile
        allowed_extra = min(24.0, max(0.0, max_y1 - base_rect.y1 - 2.0))
        if allowed_extra > 4.0:
            for extra_y in (6.0, 12.0, allowed_extra):
                expanded_rect = fitz.Rect(base_rect.x0, base_rect.y0, base_rect.x1, base_rect.y1 + extra_y)
                fs = orig_fontsize * 0.85
                while fs >= 4.5:
                    rc = scratch_page.insert_textbox(expanded_rect, text, fontsize=fs, fontname=fontname, align=align)
                    if rc >= 0:
                        return fs, expanded_rect
                    fs -= 0.25

        # 3. Fallback finale con min_fontsize
        fallback_fs = max(4.5, orig_fontsize * 0.60)
        return fallback_fs, base_rect

    def translate_pdf_file(
        self,
        input_path: Union[str, Path],
        output_path: Union[str, Path],
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> dict:
        """Traduce un intero file PDF mantenendo la sovrapponibilità del layout, grafica e immagini."""
        input_p = Path(input_path).resolve()
        output_p = Path(output_path).resolve()

        if not input_p.exists():
            raise FileNotFoundError(f"File PDF di input non trovato: {input_p}")

        output_p.parent.mkdir(parents=True, exist_ok=True)

        doc = fitz.open(str(input_p))
        total_pages = len(doc)

        stats = {
            "pages": total_pages,
            "blocks_translated": 0,
            "blocks_skipped_math_table": 0,
            "blocks_skipped_bib": 0,
        }

        self._log(f"Inizio traduzione PDF: {input_p.name} ({total_pages} pagine)")

        in_bibliography = False

        for page_idx in range(total_pages):
            page = doc[page_idx]
            page_num = page_idx + 1

            if progress_callback:
                progress_callback(page_num, total_pages, f"Analisi pagina {page_num}/{total_pages}")

            # Raccogli regioni di tabelle, immagini e diagrammi da proteggere
            table_rects = self._collect_table_rects(page)
            image_rects, diagram_clusters = self._collect_diagram_and_image_rects(page)

            # Estrazione blocchi di testo
            page_dict = page.get_text("dict", flags=fitz.TEXTFLAGS_TEXT)
            raw_blocks = page_dict.get("blocks", [])

            # Suddivisione blocchi misti (escludendo i blocchi autori/email in prima pagina)
            expanded_blocks = []
            for b in raw_blocks:
                if b.get("type") == 0:
                    b_rect = fitz.Rect(b["bbox"])
                    b_text = clean_and_join_lines(b.get("lines", []))
                    if self._is_first_page_meta(page_idx, b_rect, b_text, page.rect.height):
                        continue
                    expanded_blocks.extend(self._split_mixed_block(b))

            candidates_to_translate: List[dict] = []

            for b in expanded_blocks:
                lines = b.get("lines", [])
                if not lines:
                    continue

                spans = [s for l in lines for s in l.get("spans", []) if s.get("text", "").strip()]
                if not spans:
                    continue

                clean_text = clean_and_join_lines(lines)
                if not clean_text:
                    continue

                block_rect = fitz.Rect(b["bbox"])

                # Rilevamento font, dimensione e colore dominanti pesati sul numero di caratteri
                dominant_span = max(spans, key=lambda s: len(s.get("text", "").strip()))
                dominant_size = dominant_span.get("size", 10.0)
                orig_font = dominant_span.get("font", "")
                orig_color_int = dominant_span.get("color", 0)
                orig_color = int_to_rgb(orig_color_int)

                # --- 1. GESTIONE SEZIONE BIBLIOGRAFIA ---
                if BIBLIOGRAPHY_TITLE_REGEX.match(clean_text):
                    in_bibliography = True
                    stats["blocks_skipped_bib"] += 1
                    continue

                if in_bibliography:
                    # Controlla se inizia una sezione successiva
                    is_post_bib = False
                    if POST_BIBLIOGRAPHY_REGEX.search(clean_text):
                        is_post_bib = True
                    elif dominant_size >= 11.5 and not BIB_ENTRY_REGEX.match(clean_text):
                        is_post_bib = True

                    if is_post_bib:
                        in_bibliography = False
                    else:
                        stats["blocks_skipped_bib"] += 1
                        continue

                # Controllo voce bibliografica isolata
                if BIB_ENTRY_REGEX.match(clean_text) and YEAR_REGEX.search(clean_text):
                    stats["blocks_skipped_bib"] += 1
                    continue

                # --- 2. FILTRI DI ESCLUSIONE TECNICA ---
                # A. Testo ruotato / verticale (es. scritta arXiv su margine)
                has_rotated_line = any(
                    abs(l.get("dir", (1.0, 0.0))[0] - 1.0) > 0.05 or abs(l.get("dir", (1.0, 0.0))[1]) > 0.05
                    for l in lines
                )
                if has_rotated_line:
                    stats["blocks_skipped_math_table"] += 1
                    continue

                # B. Numero di pagina o testo non alfabetico o troppo breve
                alpha_letters = len(re.findall(r"[a-zA-Z]", clean_text))
                if len(clean_text) < 3 or alpha_letters < 2 or clean_text.isdigit():
                    continue

                # C. Formule matematiche ed equazioni
                if self._is_math_or_formula(b, clean_text):
                    stats["blocks_skipped_math_table"] += 1
                    continue

                # D. Tabelle e label interne ai diagrammi
                if self._is_table_cell_or_chart_label(block_rect, clean_text, table_rects, image_rects, diagram_clusters):
                    stats["blocks_skipped_math_table"] += 1
                    continue

                # E. Autori, affiliazioni ed email in prima pagina
                if self._is_first_page_meta(page_idx, block_rect, clean_text, page.rect.height):
                    continue

                # --- 3. DETERMINAZIONE ALLINEAMENTO E STILE ---
                num_lines = len(lines)
                align = fitz.TEXT_ALIGN_LEFT
                if num_lines >= 3 and block_rect.width > 180:
                    align = fitz.TEXT_ALIGN_JUSTIFY
                elif num_lines <= 2:
                    # Centratura orizzontale
                    mid_x = (block_rect.x0 + block_rect.x1) / 2.0
                    if abs(mid_x - (page.rect.width / 2.0)) < 28.0 and not clean_text.startswith("Figure"):
                        align = fitz.TEXT_ALIGN_CENTER

                pdf_fontname = choose_pdf_font(orig_font)

                # Trova limite inferiore max_y1 per non sovrapporsi al blocco successivo
                max_y1 = page.rect.height - 30.0
                for other_b in expanded_blocks:
                    ob_rect = fitz.Rect(other_b["bbox"])
                    if ob_rect.y0 > block_rect.y1 and abs(ob_rect.x0 - block_rect.x0) < 50:
                        max_y1 = min(max_y1, ob_rect.y0)
                        break

                candidates_to_translate.append({
                    "block": b,
                    "rect": block_rect,
                    "text": clean_text,
                    "fontsize": dominant_size,
                    "fontname": pdf_fontname,
                    "color": orig_color,
                    "align": align,
                    "max_y1": max_y1,
                })

            if not candidates_to_translate:
                self._log(f"Pagina {page_num}: nessun blocco di testo da tradurre.")
                continue

            # --- 4. TRADUZIONE BATCH DEI BLOCCHI DELLA PAGINA ---
            if progress_callback:
                progress_callback(page_num, total_pages, f"Traduzione {len(candidates_to_translate)} blocchi a pag. {page_num}...")

            texts_to_translate = [c["text"] for c in candidates_to_translate]
            translated_texts = self.translator.translate_batch(texts_to_translate)

            # --- 5. REDAZIONE CHIRURGICA DEL TESTO ORIGINALE ---
            # Cancella solo ed esclusivamente il testo senza toccare grafica e immagini
            for c in candidates_to_translate:
                lines = c["block"].get("lines", [])
                for l in lines:
                    for s in l.get("spans", []):
                        s_bbox = fitz.Rect(s["bbox"])
                        if s_bbox.is_valid and not s_bbox.is_empty:
                            page.add_redact_annot(s_bbox, fill=False)

            page.apply_redactions(
                images=fitz.PDF_REDACT_IMAGE_NONE,
                graphics=fitz.PDF_REDACT_LINE_ART_NONE,
                text=fitz.PDF_REDACT_TEXT_REMOVE,
            )

            # --- 6. INSERIMENTO DEL TESTO TRADOTTO SOVRAPPONIBILE ---
            scratch_doc = fitz.open()
            scratch_page = scratch_doc.new_page(width=page.rect.width, height=page.rect.height)

            for c, tr_text in zip(candidates_to_translate, translated_texts):
                if not tr_text or not tr_text.strip():
                    continue

                best_fs, insert_rect = self._find_best_fitting_fontsize_and_rect(
                    scratch_page=scratch_page,
                    orig_rect=c["rect"],
                    text=tr_text,
                    orig_fontsize=c["fontsize"],
                    fontname=c["fontname"],
                    align=c["align"],
                    max_y1=c["max_y1"],
                )

                rc = page.insert_textbox(
                    insert_rect,
                    tr_text,
                    fontsize=best_fs,
                    fontname=c["fontname"],
                    color=c["color"],
                    align=c["align"],
                )

                # Se non è entrato per pochissimo, allarga l'altezza e riprova
                if rc < 0:
                    expanded_rect = fitz.Rect(insert_rect.x0, insert_rect.y0, insert_rect.x1, min(c["max_y1"], insert_rect.y1 + 18.0))
                    page.insert_textbox(
                        expanded_rect,
                        tr_text,
                        fontsize=max(4.5, best_fs * 0.90),
                        fontname=c["fontname"],
                        color=c["color"],
                        align=c["align"],
                    )

                stats["blocks_translated"] += 1

            scratch_doc.close()
            self._log(f"Pagina {page_num}/{total_pages}: tradotti {len(candidates_to_translate)} blocchi.")

        # Salvataggio documento compresso e pulito
        self._log(f"Salvataggio PDF tradotto in: {output_p}")
        doc.save(str(output_p), garbage=3, deflate=True)
        doc.close()

        if progress_callback:
            progress_callback(total_pages, total_pages, "Completato con successo!")

        return stats
