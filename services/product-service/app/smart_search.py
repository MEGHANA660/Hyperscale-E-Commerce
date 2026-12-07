"""Smart search: find the products closest in meaning to what the shopper typed.

Two engines live here, and SmartIndex picks one:

  1. "embeddings" (preferred). Every product's text (name, category, description) and the
     query are turned into a vector by a small pre-trained sentence-embedding model
     (all-MiniLM-L6-v2, run locally with fastembed / ONNX, no API key, no internet at
     request time). Products are ranked by cosine similarity, so "something to listen
     to music" can reach headphones even if no word matches.
  2. "tfidf" (fallback). Classic information retrieval: weighted words plus 3-letter
     chunks, cosine similarity, and a tiny hand-written synonym list. Used when fastembed
     or the model is not installed, so the service never breaks because of this feature.

Every result carries "engine" so you can see which one answered.
Set SMART_ENGINE=tfidf to force the fallback. The model is never downloaded while the
service runs (set SMART_ALLOW_DOWNLOAD=1 to allow it, as the evaluation script does). EMBED_MIN_SCORE sets the cut-off for the
embedding engine (default 0.30, not tuned on a big data set).
"""
import math
import os
import re
from collections import Counter
from typing import Callable, Dict, List, Optional

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBED_MIN_SCORE = float(os.getenv("EMBED_MIN_SCORE", "0.30"))

# ---------------------------------------------------------------------------
# Engine 1: sentence embeddings
# ---------------------------------------------------------------------------
_model = None
_model_tried = False
_text_cache: Dict[str, List[float]] = {}  # text -> unit vector, so products are embedded once


def _load_model():
    """Load the embedding model once. Returns None if fastembed or the model is missing."""
    global _model, _model_tried
    if not _model_tried:
        _model_tried = True
        try:
            from fastembed import TextEmbedding
            # Offline by default: the model is baked into the Docker image, so a missing model
            # fails fast instead of hanging a request on a download. SMART_ALLOW_DOWNLOAD=1 allows it.
            _model = TextEmbedding(MODEL_NAME, local_files_only=os.getenv("SMART_ALLOW_DOWNLOAD") != "1")
        except Exception:
            _model = None
    return _model


def _unit(vec) -> List[float]:
    v = [float(x) for x in vec]
    norm = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norm for x in v]


def _model_embed(texts: List[str]) -> List[List[float]]:
    """Embed texts with the real model, remembering every text it has already seen."""
    missing = [t for t in dict.fromkeys(texts) if t not in _text_cache]
    if missing:
        for t, vec in zip(missing, _load_model().embed(missing)):
            _text_cache[t] = _unit(vec)
    return [_text_cache[t] for t in texts]


def _product_text(p: Dict) -> str:
    return ". ".join(x for x in (p.get("name"), p.get("category"), p.get("description")) if x)


class EmbeddingIndex:
    def __init__(self, products: List[Dict], embed: Callable[[List[str]], List[List[float]]],
                 min_score: float = EMBED_MIN_SCORE):
        self.products = products
        self.embed = embed
        self.min_score = min_score
        self.vectors = embed([_product_text(p) for p in products])

    def search(self, query: str, limit: int = 10) -> List[Dict]:
        q = self.embed([query])[0]
        scored = []
        for p, vec in zip(self.products, self.vectors):
            score = sum(a * b for a, b in zip(q, vec))
            if score >= self.min_score:
                scored.append((score, p))
        scored.sort(key=lambda t: t[0], reverse=True)
        return [{**p, "score": round(s, 3)} for s, p in scored[:limit]]


# ---------------------------------------------------------------------------
# Engine 2: TF-IDF (fallback)
# ---------------------------------------------------------------------------
# Hand-written, deliberately tiny. Each word also searches for the others in its group.
SYNONYMS = [
    {"earphones", "earbuds", "headphones", "headset", "airpods"},
    {"sneakers", "shoes", "footwear", "trainers"},
    {"tshirt", "tee", "shirt", "top"},
    {"laptop", "notebook", "computer"},
    {"phone", "mobile", "smartphone", "cellphone"},
    {"bag", "backpack", "handbag", "purse"},
    {"watch", "smartwatch", "wristwatch"},
    {"cream", "moisturiser", "moisturizer", "lotion"},
]
MIN_SCORE = 0.15


def _words(text: str) -> List[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]  # crude plural strip: "earbuds" -> "earbud"
        out.append(w)
    return out


def _trigrams(word: str) -> List[str]:
    padded = f"#{word}#"
    return [padded[i:i + 3] for i in range(len(padded) - 2)] if len(word) > 2 else []


def _features(name: str, category: str, description: str) -> Counter:
    feats: Counter = Counter()
    for w in _words(name):
        feats["w:" + w] += 3
        for g in _trigrams(w):
            feats["g:" + g] += 1
    for w in _words(category):
        feats["w:" + w] += 2
    for w in _words(description):
        feats["w:" + w] += 1
    return feats


def _expand(query: str) -> str:
    words = set(re.findall(r"[a-z0-9]+", query.lower()))
    extra = set()
    for group in SYNONYMS:
        if words & group:
            extra |= group - words
    return query + " " + " ".join(sorted(extra))


class TfidfIndex:
    def __init__(self, products: List[Dict]):
        self.products = products
        docs = [_features(p["name"], p.get("category", ""), p.get("description", "")) for p in products]
        n = len(docs)
        df: Counter = Counter()
        for d in docs:
            df.update(d.keys())
        self.idf = {f: math.log((1 + n) / (1 + c)) + 1.0 for f, c in df.items()}
        self.vectors = [self._weigh(d) for d in docs]

    def _weigh(self, feats: Counter) -> Dict[str, float]:
        vec = {f: (1 + math.log(c)) * self.idf.get(f, 0.0) for f, c in feats.items() if f in self.idf}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {f: v / norm for f, v in vec.items()}

    def search(self, query: str, limit: int = 10) -> List[Dict]:
        q = _expand(query)
        qvec = self._weigh(_features(q, "", ""))
        scored = []
        for p, vec in zip(self.products, self.vectors):
            score = sum(w * vec.get(f, 0.0) for f, w in qvec.items())
            if score >= MIN_SCORE:
                scored.append((score, p))
        scored.sort(key=lambda t: t[0], reverse=True)
        return [{**p, "score": round(s, 3)} for s, p in scored[:limit]]


# ---------------------------------------------------------------------------
# What the rest of the service uses
# ---------------------------------------------------------------------------
class SmartIndex:
    """Same interface as before: SmartIndex(products).search(query, limit)."""

    def __init__(self, products: List[Dict], engine: Optional[str] = None,
                 embed: Optional[Callable[[List[str]], List[List[float]]]] = None):
        engine = engine or os.getenv("SMART_ENGINE", "auto")
        self.engine = "tfidf"
        self._impl = None
        if engine in ("auto", "embeddings"):
            if embed is None and _load_model() is not None:
                embed = _model_embed
            if embed is not None:
                try:
                    self._impl = EmbeddingIndex(products, embed)
                    self.engine = "embeddings"
                except Exception:
                    self._impl = None  # never break search because of the model
        if self._impl is None:
            self._impl = TfidfIndex(products)

    def search(self, query: str, limit: int = 10) -> List[Dict]:
        try:
            results = self._impl.search(query, limit)
            engine = self.engine
        except Exception:
            if self.engine == "tfidf":
                raise
            results = TfidfIndex(self._impl.products).search(query, limit)
            engine = "tfidf"
        return [{**r, "engine": engine} for r in results]
