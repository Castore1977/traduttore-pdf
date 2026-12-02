import os
import unittest
import zipfile
from pathlib import Path
import fitz

from translator import OfflineTranslator


ROOT_DIR = Path(__file__).resolve().parent.parent
INPUT_PDF = ROOT_DIR / "Input" / "1706.03762v7.pdf"
OUTPUT_PDF = ROOT_DIR / "Output" / "1706.03762v7.pdf"
PORTABLE_ZIP = ROOT_DIR / "dist" / "TraduttorePDF_Windows_Portable.zip"


class TestUAT(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.translator = OfflineTranslator()

    def test_1_offline_translation_and_reference_protection(self):
        """Verifica che OfflineTranslator traduca offline preservando citazioni, riferimenti ed URL."""
        sample = (
            "As shown in Figure 1 and Table 2, our model [1] and [12, 15] "
            "uses Eq. (1) described at https://arxiv.org/abs/1706.03762 to translate text."
        )
        translated = self.translator.translate_text(sample)

        self.assertNotEqual(translated.strip().lower(), sample.strip().lower())
        self.assertIn("[1]", translated)
        self.assertIn("[12, 15]", translated)
        self.assertIn("Figure 1", translated)
        self.assertIn("Table 2", translated)
        self.assertIn("Eq. (1)", translated)
        self.assertIn("https://arxiv.org/abs/1706.03762", translated)

    def test_2_geometry_and_images_overlap(self):
        """Confronta Input/1706.03762v7.pdf e Output/1706.03762v7.pdf per geometria e immagini."""
        self.assertTrue(INPUT_PDF.exists(), f"Input PDF mancante: {INPUT_PDF}")
        self.assertTrue(OUTPUT_PDF.exists(), f"Output PDF mancante: {OUTPUT_PDF}")

        doc_in = fitz.open(str(INPUT_PDF))
        doc_out = fitz.open(str(OUTPUT_PDF))
        try:
            self.assertEqual(len(doc_in), len(doc_out), "Il numero di pagine deve essere identico")
            for idx in range(len(doc_in)):
                page_in = doc_in[idx]
                page_out = doc_out[idx]
                self.assertAlmostEqual(
                    page_in.rect.width,
                    page_out.rect.width,
                    places=2,
                    msg=f"Larghezza diversa a pagina {idx + 1}",
                )
                self.assertAlmostEqual(
                    page_in.rect.height,
                    page_out.rect.height,
                    places=2,
                    msg=f"Altezza diversa a pagina {idx + 1}",
                )
                self.assertEqual(
                    len(page_in.get_images()),
                    len(page_out.get_images()),
                    msg=f"Numero immagini diverso a pagina {idx + 1}",
                )
        finally:
            doc_in.close()
            doc_out.close()

    def test_3_italian_body_translation_and_integrity(self):
        """Verifica che il corpo (es. pagine 1 e 2) sia tradotto in italiano senza blocchi corrotti."""
        doc_out = fitz.open(str(OUTPUT_PDF))
        try:
            p1_text = doc_out[0].get_text("text").lower()
            p2_text = doc_out[1].get_text("text").lower()
            combined = p1_text + "\n" + p2_text

            expected_italian_words = ["modelli", "attenzione", "sequenza", "traduzione"]
            found = [w for w in expected_italian_words if w in combined]
            self.assertGreaterEqual(
                len(found),
                3,
                f"Attese parole italiane nelle prime 2 pagine, trovate solo: {found}",
            )
            # Verifica assenza di placeholder non risolti su tutte le pagine
            full_doc_text = "\n".join(p.get_text("text") for p in doc_out)
            self.assertNotIn("__REF_", full_doc_text, "Trovati placeholder __REF_ non risolti")
            self.assertNotIn("__REP_", full_doc_text, "Trovati placeholder __REP_ non risolti")
            self.assertNotIn("[990", full_doc_text, "Trovati placeholder [990X] non risolti")
            self.assertNotIn("@@", combined, "Placeholder non sostituiti trovati nel testo")
            self.assertNotIn("xph", combined, "Token segnaposto residui trovati nel testo")
            self.assertGreater(len(p1_text.strip()), 500, "Pagina 1 troppo corta o vuota")
            self.assertGreater(len(p2_text.strip()), 500, "Pagina 2 troppo corta o vuota")
        finally:
            doc_out.close()

    def test_4_bibliography_preservation_in_original(self):
        """Verifica che la sezione References (pagine 10-12) sia rimasta intatta in inglese."""
        doc_out = fitz.open(str(OUTPUT_PDF))
        try:
            bib_text = "\n".join(doc_out[p].get_text("text") for p in range(9, 12))
            self.assertIn("References", bib_text)
            self.assertIn("[1] Jimmy Lei Ba, Jamie Ryan Kiros, and Geoffrey E Hinton.", bib_text)
            self.assertIn("Layer normalization.", bib_text)
            self.assertIn("[2] Dzmitry Bahdanau, Kyunghyun Cho, and Yoshua Bengio.", bib_text)
            self.assertIn("Neural machine translation by jointly", bib_text)
            self.assertIn("learning to align and translate.", bib_text)
        finally:
            doc_out.close()

    def test_5_math_formulas_and_tables_preservation(self):
        """Verifica che le equazioni chiave e i valori numerici delle tabelle siano rimasti intatti."""
        doc_out = fitz.open(str(OUTPUT_PDF))
        try:
            full_text = "\n".join(page.get_text("text") for page in doc_out)
            # Pagina 4 contiene l'equazione Attention(Q, K, V) = softmax(...)
            self.assertIn("Attention(Q, K, V ) = softmax", full_text)
            # Valori numerici di tabelle (es. BLEU score 28.4 in Table 1 / Pagina 8, F1 91.3 / 93.3 in Pagina 10)
            self.assertIn("28.4", full_text)
            self.assertIn("91.3", full_text)
            self.assertIn("93.3", full_text)
        finally:
            doc_out.close()

    def test_6_windows_portable_package_verification(self):
        """Verifica l'esistenza, la dimensione (> 80 MB) e il contenuto completo dello ZIP Windows Portable."""
        self.assertTrue(
            PORTABLE_ZIP.exists(),
            f"Pacchetto Windows Portable mancante: {PORTABLE_ZIP}",
        )
        size_mb = PORTABLE_ZIP.stat().st_size / (1024 * 1024)
        self.assertGreater(
            size_mb,
            80.0,
            f"Dimensione ZIP ({size_mb:.2f} MB) inferiore a 80 MB",
        )

        with zipfile.ZipFile(PORTABLE_ZIP, "r") as zf:
            names = zf.namelist()
            joined_names = "\n".join(names)

            required_suffixes = [
                "runtime/pythonw.exe",
                "runtime/python.exe",
                "models/opus-mt-en-it-ct2/model.bin",
                "gui_app.py",
                "translate_pdf.py",
                "pdf_processor.py",
                "translator.py",
                "Avvia_Traduttore_PDF.bat",
                "Avvia_Traduttore_PDF.vbs",
                "Traduci_Cartella_Input_CLI.bat",
            ]
            for req in required_suffixes:
                self.assertTrue(
                    any(n.endswith(req) for n in names),
                    f"File richiesto mancante nello ZIP: {req}",
                )

            # Verifica pacchetti binari win_amd64 (fitz/pymupdf, ctranslate2, sentencepiece)
            self.assertTrue(
                any("fitz/" in n for n in names) and any(("fitz/" in n or "pymupdf/" in n) and n.endswith(".pyd") for n in names),
                "Modulo binario Windows fitz/pymupdf (.pyd) mancante nello ZIP",
            )
            self.assertTrue(
                any("ctranslate2/" in n and n.endswith(".pyd") for n in names),
                "Modulo binario Windows ctranslate2 (.pyd) mancante nello ZIP",
            )
            self.assertTrue(
                any("sentencepiece/" in n and n.endswith(".pyd") for n in names),
                "Modulo binario Windows sentencepiece (.pyd) mancante nello ZIP",
            )


if __name__ == "__main__":
    unittest.main()
