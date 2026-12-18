"""ML phase B: train the line model and measure it on a doctor style it never saw.

Usage (repo root):
    python FULL_CODE/scripts/ml_build_data.py          # once: outputs/ml/lines.jsonl
    python FULL_CODE/scripts/ml_train.py --loso        # leave one style out, 5 folds: the honest number
    python FULL_CODE/scripts/ml_train.py --final       # train on everything -> caresetu/model/line_model.npz

Leave-one-style-out: the pack has 5 doctor styles (named by their medicine heading). Each fold trains on
the originals and variants of 4 styles and tests on the 5th style's originals and variants, which the model
never saw. Reported per label: precision, recall, F1; and for medicine lines, recall on the variants whose
headings were renamed or dropped (the case the rules cannot handle).
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
import time

import _bootstrap  # noqa: F401
import numpy as np

from caresetu import config, linemodel
from caresetu.linedata import LABELS

KEY = ("MED", "STOP", "WARN", "FOLLOWUP", "DIET", "ACTIVITY", "NARRATIVE")


def load():
    path = config.OUTPUTS_DIR / "ml" / "lines.jsonl"
    recs = [json.loads(line) for line in open(path, encoding="utf-8")]
    # feature names are plain strings, so the cache is JSON: loading it cannot run code (no pickle)
    cache = config.OUTPUTS_DIR / "ml" / "feats.json"
    if cache.exists() and cache.stat().st_mtime > path.stat().st_mtime:
        feats = json.loads(cache.read_text(encoding="utf-8"))
    else:
        t = time.time()
        feats = [linemodel.line_features([x for x, _ in r["rows"]]) for r in recs]
        cache.write_text(json.dumps(feats, ensure_ascii=False), encoding="utf-8")
        print(f"features for {len(recs)} records in {time.time() - t:.0f}s")
    return recs, feats


def prf(gold: list[str], pred: list[str], lab: str) -> tuple[float, float, float, int]:
    tp = sum(g == lab and p == lab for g, p in zip(gold, pred, strict=True))
    fp = sum(g != lab and p == lab for g, p in zip(gold, pred, strict=True))
    fn = sum(g == lab and p != lab for g, p in zip(gold, pred, strict=True))
    pr = tp / (tp + fp) if tp + fp else 1.0
    rc = tp / (tp + fn) if tp + fn else 1.0
    return pr, rc, 2 * pr * rc / (pr + rc) if pr + rc else 0.0, tp + fn


def loso(recs, feats, **kw) -> None:
    styles = sorted({r["style"] for r in recs if r["style"]})
    total_gold, total_pred, hard_gold, hard_pred = [], [], [], []
    confusion = collections.Counter()
    for s in styles:
        tr = [i for i, r in enumerate(recs) if r["style"] != s]
        te = [i for i, r in enumerate(recs) if r["style"] == s]
        t = time.time()
        model = linemodel.train_feats(
            [feats[i] for i in tr], [[lab for _, lab in recs[i]["rows"]] for i in tr], **kw
        )
        gold, pred, hg, hp = [], [], [], []
        for i in te:
            labs = [lab for _, lab in recs[i]["rows"]]
            p = model.proba_feats(feats[i]).argmax(1)
            pl = [LABELS[k] for k in p]
            gold += labs
            pred += pl
            if {"rename_headings", "drop_headings"} & set(recs[i]["ops"]):
                hg += labs
                hp += pl
        confusion.update((g, p) for g, p in zip(gold, pred, strict=True) if g != p)
        pr, rc, f1, n = prf(gold, pred, "MED")
        hpr, hrc, _, hn = prf(hg, hp, "MED")
        spr, src, _, sn = prf(gold, pred, "STOP")
        print(
            f"held-out style {s!r:34s} MED P {pr:.3f} R {rc:.3f} F1 {f1:.3f} (n={n}) | "
            f"headings renamed/dropped: P {hpr:.3f} R {hrc:.3f} (n={hn}) | "
            f"STOP P {spr:.3f} R {src:.3f} (n={sn}) "
            f"| {time.time() - t:.0f}s"
        )
        total_gold += gold
        total_pred += pred
        hard_gold += hg
        hard_pred += hp
    print("\nall 5 held-out folds together:")
    for lab in KEY:
        pr, rc, f1, n = prf(total_gold, total_pred, lab)
        hpr, hrc, hf1, hn = prf(hard_gold, hard_pred, lab)
        print(
            f"  {lab:10s} P {pr:.3f} R {rc:.3f} F1 {f1:.3f} (n={n:6d})   "
            f"headings renamed/dropped: P {hpr:.3f} R {hrc:.3f} F1 {hf1:.3f}"
        )
    acc = np.mean([g == p for g, p in zip(total_gold, total_pred, strict=True)])
    print(f"  line accuracy {acc:.4f} over {len(total_gold)} lines")
    print("most common mistakes (gold -> predicted):", confusion.most_common(10))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--loso", action="store_true")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--epochs", type=int, default=6)
    args = ap.parse_args()
    recs, feats = load()
    names = linemodel.person_name_tokens(config.load_summaries().values())
    print(f"name words left out of the vocabulary: {len(names)}")
    if args.loso:
        loso(recs, feats, epochs=args.epochs, exclude_tokens=names)
    if args.final:
        model = linemodel.train_feats(
            feats, [[lab for _, lab in r["rows"]] for r in recs], epochs=args.epochs, exclude_tokens=names
        )
        model.save()
        size = linemodel.MODEL_PATH.stat().st_size
        print(
            f"saved {linemodel.MODEL_PATH} ({len(model.vocab)} features x {len(LABELS)} labels, {size} bytes)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
