#!/usr/bin/env python3
"""Motore di traduzione offline EN -> IT basato su CTranslate2 e SentencePiece."""

import os
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple, Union

import ctranslate2
import sentencepiece


class OfflineTranslator:
    def __init__(
        self,
        model_dir: Optional[Union[str, Path]] = None,
        device: str = "cpu",
        intra_threads: int = 4,
    ):
        if model_dir is None:
            # Supporto per eseguibili frozen (PyInstaller) e runtime normale
            if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
                base_path = Path(sys._MEIPASS)
            else:
                base_path = Path(__file__).resolve().parent
            model_path = base_path / "models" / "opus-mt-en-it-ct2"
        else:
            model_path = Path(model_dir)

        if not (model_path / "model.bin").exists():
            raise FileNotFoundError(
                f"Modello non trovato in {model_path}. Esegui prima 'python setup_model.py'."
            )

        self.model_path = model_path
        self.device = device
        self.intra_threads = intra_threads

        self.translator = ctranslate2.Translator(
            str(model_path),
            device=device,
            compute_type="int8",
            intra_threads=intra_threads,
        )

        source_spm = model_path / "source.spm"
        target_spm = model_path / "target.spm"

        if not source_spm.exists() or not target_spm.exists():
            raise FileNotFoundError(
                f"File sentencepiece (.spm) non trovati in {model_path}."
            )

        self.sp_source = sentencepiece.SentencePieceProcessor(model_file=str(source_spm))
        self.sp_target = sentencepiece.SentencePieceProcessor(model_file=str(target_spm))

    def _protect_references(self, text: str) -> Tuple[str, dict]:
        """Protegge URL, citazioni e riferimenti numerici speciali preservandoli durante la traduzione."""
        placeholders = {}
        counter = 0

        def replace_token(match):
            nonlocal counter
            tag = f"[990{counter}]"
            placeholders[str(counter)] = match.group(0)
            counter += 1
            return tag

        # 1. URL e arXiv
        url_regex = re.compile(r"(https?://[^\s)\]]+|www\.[^\s)\]]+|arXiv:[0-9]+\.[0-9]+v?[0-9]*)")
        text = url_regex.sub(replace_token, text)

        # 2. Citazioni tra parentesi quadre: es. [1], [1, 2], [1-5], [12, 15]
        bracket_cite_regex = re.compile(r"\[([0-9\s,\-\–\—]+)\]")
        text = bracket_cite_regex.sub(replace_token, text)

        # 3. Riferimenti espliciti a Figure, Table, Eq. (es. Figure 1, Table 2, Eq. (1))
        doc_ref_regex = re.compile(
            r"\b(?:Figure|Fig\.|Table|Tab\.|Eq\.|Equation)\s*(?:\(\d+[a-z]?\)|\d+(?:\.\d+)*[a-z]?)"
        )
        text = doc_ref_regex.sub(replace_token, text)

        return text, placeholders

    def _restore_references(self, text: str, placeholders: dict) -> str:
        """Ripristina fedelmente tutti i segnaposto protetti."""
        if not placeholders:
            return text

        def repl(match):
            idx = match.group(1)
            return placeholders.get(idx, match.group(0))

        # Ripristino primario per tag numerici [9900], [9901], ecc.
        text = re.sub(r"\[\s*990(\d+)\s*\]", repl, text)
        # Fallback nel caso in cui le parentesi quadre siano state omesse attorno a 990X
        for idx_str, orig in placeholders.items():
            text = re.sub(rf"\b990{idx_str}\b", lambda _: orig, text)

        return text

    def _split_sentences(self, text: str) -> List[str]:
        """Divide un testo in frasi proteggendo abbreviazioni comuni e decimali."""
        if not text.strip():
            return []

        # Maschera temporaneamente i punti delle abbreviazioni comuni
        abbreviations = [
            r"e\.g\.",
            r"i\.e\.",
            r"et al\.",
            r"Fig\.",
            r"Tab\.",
            r"Eq\.",
            r"Sec\.",
            r"vs\.",
            r"cf\.",
            r"al\.",
            r"Prof\.",
            r"Dr\.",
            r"No\.",
            r"Inc\.",
            r"Ltd\.",
            r"Corp\.",
        ]

        masked_text = text
        for idx, abbr in enumerate(abbreviations):
            pattern = re.compile(abbr, re.IGNORECASE)
            masked_text = pattern.sub(f"__ABBR_{idx}__", masked_text)

        # Maschera numeri decimali tipo 3.14 o versioni 2.0
        masked_text = re.sub(r"(\d+)\.(\d+)", r"\1__DECIMAL_POINT__\2", masked_text)

        # Splitting su terminatori di frase (.!?) seguiti da spazio o newline
        sentence_end = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'«“\(\[])")
        raw_sentences = sentence_end.split(masked_text)

        sentences = []
        for s in raw_sentences:
            s = s.strip()
            if not s:
                continue
            # Ripristina decimali
            s = s.replace("__DECIMAL_POINT__", ".")
            # Ripristina abbreviazioni
            for idx, abbr in enumerate(abbreviations):
                cleaned_abbr = abbr.replace(r"\.", ".")
                s = s.replace(f"__ABBR_{idx}__", cleaned_abbr)
            sentences.append(s)

        return sentences

    def _clean_paragraph(self, text: str) -> str:
        """Pulisce a-capo e sillabazione a fine riga (es. 'trans-\nformer' -> 'transformer')."""
        # Unisce parole spezzate con trattino a fine riga
        text = re.sub(r"(\w+)-\s*\n\s*(\w+)", r"\1\2", text)
        # Sostituisce newline singoli con spazio, preservando doppi newline
        text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
        # Normalizza spazi multipli
        text = re.sub(r"[ \t]+", " ", text)
        return text.strip()

    def translate_text(self, text: str) -> str:
        """Traduce un singolo paragrafo o frammento di testo."""
        res = self.translate_batch([text])
        return res[0] if res else ""

    def translate_batch(self, texts: List[str]) -> List[str]:
        """Traduce un batch di paragrafi o testi preservando struttura e riferimenti."""
        if not texts:
            return []

        results = []
        all_sentences = []
        sentence_map = []  # Mappa per ricomporre ogni testo originale dalle sue frasi

        for text_idx, text in enumerate(texts):
            cleaned = self._clean_paragraph(text)
            if not cleaned:
                sentence_map.append([])
                continue

            protected, placeholders = self._protect_references(cleaned)
            sents = self._split_sentences(protected)

            start_idx = len(all_sentences)
            for s in sents:
                all_sentences.append((s, placeholders))
            end_idx = len(all_sentences)

            sentence_map.append(list(range(start_idx, end_idx)))

        if not all_sentences:
            return ["" for _ in texts]

        # Tokenizzazione SentencePiece per CTranslate2 (rimuovendo eventuali simboli di nota iniziali come *)
        tokenized_batch = []
        leading_prefixes = []
        for sent, _ in all_sentences:
            m_lead = re.match(r"^([*+†‡§]+\s*)", sent)
            if m_lead:
                leading_prefixes.append(m_lead.group(1))
                clean_sent = sent[m_lead.end():] or sent
            else:
                leading_prefixes.append("")
                clean_sent = sent
            tokens = self.sp_source.encode(clean_sent, out_type=str)
            # Per modelli Marian/opus-mt in CTranslate2 si aggiunge </s>
            tokens.append("</s>")
            tokenized_batch.append(tokens)

        # Traduzione batch con parametri ottimali
        translations = self.translator.translate_batch(
            tokenized_batch,
            beam_size=2,
            max_decoding_length=256,
            repetition_penalty=1.2,
            no_repeat_ngram_size=3,
        )

        # Decodifica Target SentencePiece
        decoded_sentences = []
        for (sent, placeholders), prefix, tr in zip(all_sentences, leading_prefixes, translations):
            out_tokens = tr.hypotheses[0]
            # Rimozione dei token speciali
            filtered_tokens = [t for t in out_tokens if t not in ("</s>", "<pad>")]
            decoded = self.sp_target.decode(filtered_tokens)
            restored = prefix + self._restore_references(decoded, placeholders)
            decoded_sentences.append(restored)

        # Ricomposizione dei testi originali
        for text_idx, sent_indices in enumerate(sentence_map):
            if not sent_indices:
                results.append("")
            else:
                combined = " ".join(decoded_sentences[i] for i in sent_indices)
                results.append(combined.strip())

        return results


if __name__ == "__main__":
    print("Test OfflineTranslator syntax and initialization check.")
