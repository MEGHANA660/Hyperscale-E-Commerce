"""Embedding search plumbing. The real model is NOT used here (it needs a download),
so a tiny fake embedder stands in. These tests check ranking, the cut-off, caching and
the fallback, not how good the real model is. That is measured by benchmarks/smart_search_eval.py."""
import importlib.util
import os

PRODUCTS = [
    {"id": 1, "name": "Over-Ear Wireless Headphones", "category": "Electronics", "description": "music"},
    {"id": 2, "name": "Men's Running Shoes", "category": "Fashion", "description": "sports"},
    {"id": 3, "name": "Vitamin C Face Serum", "category": "Beauty", "description": "skin"},
]

# fake "meaning" axes: audio, footwear, skincare
CONCEPTS = {"headphones": 0, "music": 0, "listen": 0, "shoes": 1, "running": 1, "serum": 2, "skin": 2}


def load():
    path = os.path.join(os.path.dirname(__file__), "..", "services", "product-service", "app", "smart_search.py")
    spec = importlib.util.spec_from_file_location("smart_search_embed_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_embed(calls=None):
    def embed(texts):
        if calls is not None:
            calls.append(list(texts))
        out = []
        for t in texts:
            v = [0.0, 0.0, 0.0]
            for w in t.lower().replace(".", " ").split():
                if w in CONCEPTS:
                    v[CONCEPTS[w]] += 1.0
            norm = sum(x * x for x in v) ** 0.5 or 1.0
            out.append([x / norm for x in v])
        return out
    return embed


def test_embeddings_engine_ranks_by_meaning():
    mod = load()
    idx = mod.SmartIndex(PRODUCTS, engine="embeddings", embed=make_embed())
    results = idx.search("something to listen to")
    assert idx.engine == "embeddings"
    assert results[0]["name"] == "Over-Ear Wireless Headphones"
    assert results[0]["engine"] == "embeddings"


def test_below_cutoff_returns_nothing():
    mod = load()
    idx = mod.SmartIndex(PRODUCTS, engine="embeddings", embed=make_embed())
    assert idx.search("xyzzy") == []


def test_tfidf_can_be_forced():
    mod = load()
    idx = mod.SmartIndex(PRODUCTS, engine="tfidf", embed=make_embed())
    assert idx.engine == "tfidf"
    assert all(r["engine"] == "tfidf" for r in idx.search("headphones"))


def test_falls_back_when_embedder_breaks():
    mod = load()

    def broken(texts):
        raise RuntimeError("model missing")

    idx = mod.SmartIndex(PRODUCTS, engine="embeddings", embed=broken)
    assert idx.engine == "tfidf"
    assert idx.search("headphones")[0]["name"] == "Over-Ear Wireless Headphones"


def test_falls_back_when_query_embedding_fails():
    mod = load()
    state = {"n": 0}
    good = make_embed()

    def flaky(texts):
        state["n"] += 1
        if state["n"] > 1:  # first call builds the index, later calls (queries) fail
            raise RuntimeError("boom")
        return good(texts)

    idx = mod.SmartIndex(PRODUCTS, engine="embeddings", embed=flaky)
    results = idx.search("headphones")
    assert results and results[0]["engine"] == "tfidf"


def test_model_embed_remembers_texts(monkeypatch):
    mod = load()
    calls = []

    class FakeModel:
        def embed(self, texts):
            calls.append(list(texts))
            return [[1.0, 0.0] for _ in texts]

    monkeypatch.setattr(mod, "_model", FakeModel())
    monkeypatch.setattr(mod, "_model_tried", True)
    mod._text_cache.clear()
    mod._model_embed(["a", "b"])
    mod._model_embed(["a", "b", "c"])
    assert calls == [["a", "b"], ["c"]]
