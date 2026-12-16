"""Line model (ML plan, phase B): which kind of line is this? numpy only, no internet, no API.

A multinomial logistic regression over sparse binary features of each line and its neighbours. It only
answers "is this line a medicine to take / a stop / a warning sign / a follow-up / ...". It never reads a
dose, a frequency or a duration: once a line is found, the rules and drug_reference.csv read every value
from the source text, as before.

Features of a line (all lower-cased; digits are replaced by '0'; a drug name from drug_reference.csv is
replaced by 'zdrug', or 'zhdrug' for a hospital-only drug):
- its words and word pairs;
- its shape: bullet type, indentation, ends with ':', all capitals, length, a dose amount, a slot pattern
  (1-0-1), a frequency code or phrase, a duration, a date, where the first drug name stands;
- the shape and drug flags of the lines just before and after it;
- the words of the nearest heading-like line above it;
- its position in the summary (tenths).
The vocabulary keeps only features seen in at least `min_df` training summaries, and training leaves out every
word that appears in a patient's or doctor's name in the training summaries (`person_name_tokens`), so the
model file holds no names (checked by tests/test_linemodel.py).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import reference
from .linedata import LABELS

MODEL_PATH = Path(__file__).resolve().parent / "model" / "line_model.npz"

_TOKEN_RE = re.compile(r"[a-z]+|\d+")
_DOSE_RE = re.compile(r"\d\s*(?:mg|mcg|g|units?|iu|ml|puffs?|drops?|tabs?|tablets?|caps?)\b", re.I)
_SLOT_RE = re.compile(r"\b[\d½¼¾.]+\s*-\s*[\d½¼¾.]+\s*-\s*[\d½¼¾.]+\b")
_FREQ_RE = re.compile(
    r"\b(?:od|bd|bid|tds|tid|qid|hs|sos|stat|prn|weekly|once|twice|thrice|daily|times a day|"
    r"every \d+ hours?|at bedtime|when needed|if needed)\b",
    re.I,
)
_DUR_RE = re.compile(
    r"\bx\s*\d+\s*/\s*(?:7|52|12)\b|\bfor\s+(?:\d+|[a-z]+)\s+(?:days?|weeks?|months?)\b|lifelong|"
    r"till\s+(?:next\s+)?review|until",
    re.I,
)
_DATE_RE = re.compile(
    r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}(?:st|nd|rd|th)?[ -][A-Z][a-z]{2}"
)
_BULLET_RE = re.compile(r"^\s*(\(?\d{1,2}[.)]|[-•*]|\|)\s*")
_BORDER_RE = re.compile(r"^\s*\+[-+=]+\+?\s*$")


def _drug_spans(line: str) -> tuple[str, list[str]]:
    """Line with drug names replaced by placeholders, and the drug flags."""
    hits = reference.find_drugs(line)
    flags = []
    out, pos = [], 0
    for h in hits:
        out.append(line[pos : h.start])
        disc = reference.is_discharge_drug(h.generic)
        out.append(" zdrug " if disc else " zhdrug ")
        pos = h.end
    out.append(line[pos:])
    if hits:
        flags.append("drug" if any(reference.is_discharge_drug(h.generic) for h in hits) else "hdrug_only")
        if len({h.generic for h in hits}) > 1:
            flags.append("drug2+")
        lead = (
            len(_BULLET_RE.match(line).group(0)) if _BULLET_RE.match(line) else len(line) - len(line.lstrip())
        )
        first = hits[0].start - lead
        flags.append("drug_at_start" if first < 12 else "drug_at_mid" if first < 40 else "drug_late")
    return "".join(out), flags


def _shape(line: str) -> list[str]:
    s = line.strip()
    f = []
    m = _BULLET_RE.match(line)
    if _BORDER_RE.match(line):
        f.append("border")
    elif m:
        b = m.group(1)
        f.append("b_pipe" if b == "|" else "b_num" if b[-1] in ".)" else "b_dash")
    else:
        f.append("b_none")
    indent = len(line) - len(line.lstrip())
    f.append("ind0" if indent == 0 else "ind1" if indent < 4 else "ind4")
    if s.endswith(":") or s.endswith(" -"):
        f.append("ends_colon")
    letters = re.sub(r"[^A-Za-z]", "", s)
    if len(letters) > 3 and letters.isupper():
        f.append("caps")
    if s.startswith(("#", "**")):
        f.append("md_head")
    n = len(_TOKEN_RE.findall(s.lower()))
    f.append("len1" if n <= 3 else "len2" if n <= 8 else "len3" if n <= 15 else "len4")
    for name, rx in (
        ("dose", _DOSE_RE),
        ("slot", _SLOT_RE),
        ("freq", _FREQ_RE),
        ("dur", _DUR_RE),
        ("date", _DATE_RE),
    ):
        if rx.search(s):
            f.append(name)
    return f


def _heading_like(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 60:
        return False
    letters = re.sub(r"[^A-Za-z]", "", s)
    return s.endswith((":", " -")) or s.startswith(("#", "**")) or (len(letters) > 3 and letters.isupper())


def line_features(lines: list[str]) -> list[list[str]]:
    """Feature names for every line of one summary (lines in order, blank lines left out by the caller)."""
    own, short = [], []
    for line in lines:
        text, dflags = _drug_spans(line)
        toks = ["0" if t.isdigit() else t for t in _TOKEN_RE.findall(text.lower())]
        shape = _shape(line) + dflags
        feats = ["w:" + t for t in toks] + ["bi:" + a + "_" + b for a, b in zip(toks, toks[1:], strict=False)]
        own.append(feats + ["s:" + x for x in shape])
        short.append(shape)
    out = []
    heading: list[str] = []
    n = len(lines)
    for i, line in enumerate(lines):
        f = list(own[i])
        f += ["p:" + x for x in (short[i - 1] if i > 0 else ["none"])]
        f += ["n:" + x for x in (short[i + 1] if i + 1 < n else ["none"])]
        f += ["p2:" + x for x in short[i - 2] if x.startswith(("drug", "b_", "dose"))] if i > 1 else []
        f += ["n2:" + x for x in short[i + 2] if x.startswith(("drug", "b_", "dose"))] if i + 2 < n else []
        f += ["h:" + t for t in heading]
        f.append(f"pos{min(9, 10 * i // max(n, 1))}")
        f.append("bias")
        out.append(f)
        if _heading_like(line):
            heading = sorted(set(_TOKEN_RE.findall(re.sub(r"\d", "", line.lower()))))[:8]
    return out


@dataclass
class LineModel:
    vocab: dict[str, int]
    W: np.ndarray  # (features, labels)
    labels: tuple[str, ...] = LABELS

    def _index(self, feats: list[list[str]]) -> tuple[np.ndarray, np.ndarray]:
        idx, ptr = [], [0]
        for f in feats:
            ids = sorted({self.vocab[x] for x in f if x in self.vocab})
            idx += ids
            ptr.append(len(idx))
        return np.array(idx, dtype=np.int64), np.array(ptr, dtype=np.int64)

    def proba_feats(self, feats: list[list[str]]) -> np.ndarray:
        idx, ptr = self._index(feats)
        return _softmax(_logits(self.W, idx, ptr))

    def predict(self, lines: list[str]) -> list[tuple[str, float]]:
        """(label, probability) for each line."""
        if not lines:
            return []
        p = self.proba_feats(line_features(lines))
        best = p.argmax(1)
        return [(self.labels[k], float(p[i, k])) for i, k in enumerate(best)]

    def save(self, path: Path = MODEL_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        names = sorted(self.vocab, key=self.vocab.get)
        np.savez_compressed(path, W=self.W.astype(np.float32), vocab=np.array(json.dumps(names)))

    @classmethod
    def load(cls, path: Path = MODEL_PATH) -> LineModel:
        z = np.load(path)
        names = json.loads(str(z["vocab"]))
        return cls({n: i for i, n in enumerate(names)}, z["W"].astype(np.float64))


_PERSON_RE = re.compile(
    r"(?:\bName\s*[:\-]\s*|\bDr\.?\s+)([A-Z][a-z]+(?:\s+[A-Z]\.?(?=\s))*(?:\s+[A-Z][a-z]+){0,3})"
)


# header words that can follow a name without punctuation ('Name: A B Age/Sex: ...')
_NOT_NAMES = {
    "age",
    "sex",
    "uhid",
    "unit",
    "ward",
    "bed",
    "dept",
    "department",
    "consultant",
    "resident",
    "doa",
    "dod",
}


def person_name_tokens(texts) -> set[str]:
    """Lower-case words of every 'Name: ...' and 'Dr. ...' in the texts (3+ letters)."""
    out: set[str] = set()
    for t in texts:
        for m in _PERSON_RE.finditer(t):
            out |= {w for w in re.findall(r"[a-z]+", m.group(1).lower()) if len(w) >= 3}
    return out - _NOT_NAMES


def _logits(W: np.ndarray, idx: np.ndarray, ptr: np.ndarray) -> np.ndarray:
    """Sum of the weight rows of each line's features (every line has the 'bias' feature: none is empty)."""
    return np.add.reduceat(W[idx], ptr[:-1], axis=0)


def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


def train(docs: list[list[tuple[str, str]]], **kw) -> LineModel:
    """Train on labelled summaries: each doc is [(line, label)]."""
    feats = [line_features([t for t, _ in d]) for d in docs]
    return train_feats(feats, [[lab for _, lab in d] for d in docs], **kw)


def train_feats(
    feats_by_doc: list[list[list[str]]],
    labels_by_doc: list[list[str]],
    min_df: int = 20,
    epochs: int = 6,
    lr: float = 0.05,
    l2: float = 1e-6,
    batch: int = 4096,
    seed: int = 0,
    exclude_tokens: frozenset[str] | set[str] = frozenset(),
) -> LineModel:
    """Adam on softmax cross-entropy over precomputed features. Features holding a word of
    `exclude_tokens` (people's names) are never put in the vocabulary."""
    df: dict[str, int] = {}
    for feats in feats_by_doc:
        for x in {x for f in feats for x in f}:
            df[x] = df.get(x, 0) + 1

    def allowed(x: str) -> bool:
        return ":" not in x or not set(x.split(":", 1)[1].split("_")) & exclude_tokens

    vocab = {x: i for i, x in enumerate(sorted(x for x, c in df.items() if c >= min_df and allowed(x)))}
    model = LineModel(vocab, np.zeros((len(vocab), len(LABELS))))
    feats = [f for fd in feats_by_doc for f in fd]
    y = np.array([LABELS.index(lab) for labs in labels_by_doc for lab in labs])
    idx, ptr = model._index(feats)
    rng = np.random.default_rng(seed)
    W = model.W
    m, v, t = np.zeros_like(W), np.zeros_like(W), 0
    n, k = len(y), W.shape[1]
    for _ in range(epochs):
        order = rng.permutation(n)
        for s in range(0, n, batch):
            rows = order[s : s + batch]
            counts = ptr[rows + 1] - ptr[rows]
            bidx = np.concatenate([idx[ptr[r] : ptr[r + 1]] for r in rows])
            bptr = np.concatenate([[0], np.cumsum(counts)])
            g = _softmax(_logits(W, bidx, bptr))
            g[np.arange(len(rows)), y[rows]] -= 1
            g /= len(rows)
            rep = np.repeat(g, counts, axis=0)
            grad = np.stack([np.bincount(bidx, weights=rep[:, j], minlength=len(vocab)) for j in range(k)], 1)
            grad += l2 * W
            t += 1
            m = 0.9 * m + 0.1 * grad
            v = 0.999 * v + 0.001 * grad * grad
            W -= lr * (m / (1 - 0.9**t)) / (np.sqrt(v / (1 - 0.999**t)) + 1e-8)
    model.W = W
    return model


_LOADED: LineModel | None = None


def get_model() -> LineModel | None:
    """The trained model shipped with the code, or None if the file is missing."""
    global _LOADED
    if _LOADED is None and MODEL_PATH.exists():
        _LOADED = LineModel.load()
    return _LOADED
