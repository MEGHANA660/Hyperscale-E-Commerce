"""Smart search: rank products by how close they are to the words typed.

How it works (classic information retrieval, no external AI service, no API key):
  1. Each product becomes a vector of weighted features: its words (name words count 3x,
     category 2x, description 1x) plus 3-letter chunks of the name words, so a typo such as
     "headfones" still overlaps with "headphones".
  2. Features are weighted with TF-IDF: a word that appears in few products counts more.
  3. The query is turned into the same kind of vector, and products are ranked by cosine
     similarity (1.0 = same direction, 0.0 = nothing in common).
A very small hand-written synonym list lets "earphones" also reach "earbuds" and so on.
"""
import math
import re
from collections import Counter
from typing import Dict, List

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


class SmartIndex:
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