#!/usr/bin/env python3
"""Script per scaricare e convertire il modello Helsinki-NLP/opus-mt-en-it in formato CTranslate2 quantizzato int8."""

import sys
from pathlib import Path


def is_model_ready(model_dir: Path) -> bool:
    required_files = ["model.bin", "source.spm", "target.spm"]
    return all((model_dir / f).exists() for f in required_files)


def setup():
    base_dir = Path(__file__).resolve().parent
    model_dir = base_dir / "models" / "opus-mt-en-it-ct2"

    if is_model_ready(model_dir):
        print("Modello CTranslate2 già presente.")
        sys.exit(0)

    print("Download e conversione modello Helsinki-NLP/opus-mt-en-it in corso...")
    try:
        from huggingface_hub import snapshot_download
        import ctranslate2.converters
    except ImportError as e:
        print(f"Errore: dipendenze mancanti: {e}")
        print("Installa i requisiti con: pip install -r requirements.txt")
        sys.exit(1)

    print("Scaricamento da Hugging Face...")
    snapshot_download(repo_id="Helsinki-NLP/opus-mt-en-it")

    print(f"Conversione in CTranslate2 int8 in {model_dir}...")
    model_dir.parent.mkdir(parents=True, exist_ok=True)
    converter = ctranslate2.converters.TransformersConverter(
        "Helsinki-NLP/opus-mt-en-it",
        copy_files=["source.spm", "target.spm", "vocab.json", "tokenizer_config.json"],
    )
    converter.convert(
        output_dir=str(model_dir),
        quantization="int8",
        force=True,
    )

    if is_model_ready(model_dir):
        print("Setup completato con successo. Modello pronto.")
        sys.exit(0)
    else:
        print("Errore: alcuni file attesi non sono presenti dopo la conversione.")
        sys.exit(1)


if __name__ == "__main__":
    setup()
