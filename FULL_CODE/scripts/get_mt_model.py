"""Download Meta's NLLB-200 distilled 1.3B; convert it (CTranslate2 int8) into models/nllb_ct2.

Needs internet once, and (only for the conversion) torch + transformers + huggingface_hub:
    pip install -r FULL_CODE/requirements-mt.txt torch transformers huggingface_hub
Afterwards the app translates offline with ctranslate2 + sentencepiece only. Without the model the app works
as before: lines with no known Hindi stay in English and are flagged.
Licence: NLLB-200 is CC-BY-NC 4.0 (non-commercial use).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys

import _bootstrap  # noqa: F401

from caresetu import config, mt_hi

REPO = "facebook/nllb-200-distilled-1.3B"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(config.ROOT / "models" / "nllb_ct2"), help="folder for the model")
    args = ap.parse_args()
    from pathlib import Path

    from huggingface_hub import snapshot_download

    out = Path(args.out)
    raw = out.parent / (out.name + "_hf_download")
    snapshot_download(
        REPO, local_dir=raw, allow_patterns=["*.json", "pytorch_model.bin", "sentencepiece.bpe.model"]
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ctranslate2.converters.transformers",
            "--model",
            str(raw),
            "--output_dir",
            str(out),
            "--quantization",
            "int8",
            "--force",
        ],
        check=True,
    )
    shutil.copy(raw / "sentencepiece.bpe.model", out / "sentencepiece.bpe.model")
    shutil.rmtree(raw)
    print("model ready in", out)
    if out.resolve() == mt_hi.model_dir().resolve():
        mt_hi._engine.cache_clear()
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Hindi on a Windows console
        print("check:", mt_hi.translate(["Keep the wound clean and dry"]) or "no line passed the gate")


if __name__ == "__main__":
    main()
