"""How good is the smart search? A small hand-made test.

Each line is (what a shopper might type, text the right product's name must contain).
We compare it with a plain "LIKE %query%" search, which is what the old search did.

Run from the project root:   python benchmarks/smart_search_eval.py
Writes benchmarks/smart_search_eval.csv
"""
import csv
import importlib.util
import json
import os

os.environ.setdefault("SMART_ALLOW_DOWNLOAD", "1")  # first run downloads the ~90 MB model once
ROOT = os.path.join(os.path.dirname(__file__), "..")

spec = importlib.util.spec_from_file_location(
    "smart_search", os.path.join(ROOT, "services", "product-service", "app", "smart_search.py"))
smart_search = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smart_search)

# (query, text the right product name must contain, lower case)
CASES = [
    ("headfones", "headphones"), ("wireles earbuds", "earbuds"), ("smartwach", "smartwatch"),
    ("earphones", "ear"), ("sneekers", "sneakers"), ("running sneakers", "running shoes"),
    ("hyaluronic serum", "hyaluronic"), ("niacinamide", "niacinamide"), ("sunscren", "sunscreen"),
    ("sunglases", "sunglasses"), ("blutooth speker", "speaker"), ("gaming keybord", "keyboard"),
    ("wireless mous", "mouse"), ("laptop bakpack", "backpack"), ("beard trimer", "trimmer"),
    ("moisturizer cream", "moisturiser"), ("shampo", "shampoo"), ("mens wallet", "wallet"),
    ("denim jaket", "jacket"), ("pillow", "pillow"), ("saree", "saree"), ("kurtha", "kurta"),
    ("power bank", "power bank"), ("charger", "charger"), ("tv", "tv"), ("jeens", "jeans"),
    ("lipbalm", "lip balm"), ("silk sari", "saree"), ("foam pilow", "pillow"), ("mobile charjer", "charger"),
]


def like_search(products, query):
    q = query.lower()
    return [p for p in products
            if q in p["name"].lower() or q in (p.get("description") or "").lower()
            or q in (p.get("category") or "").lower()]


def run(engine, products):
    index = smart_search.SmartIndex(products, engine=engine)
    if index.engine != engine:
        return None
    top1 = top3 = 0
    per = []
    for query, must in CASES:
        res = index.search(query, 3)
        s1 = bool(res) and must in res[0]["name"].lower()
        s3 = any(must in p["name"].lower() for p in res)
        top1 += s1
        top3 += s3
        per.append((int(s1), int(s3), res[0]["name"] if res else ""))
    return top1, top3, per


def main():
    with open(os.path.join(ROOT, "data", "products.json"), encoding="utf-8") as f:
        products = json.load(f)

    like = [int(any(must in p["name"].lower() for p in like_search(products, q))) for q, must in CASES]
    tfidf = run("tfidf", products)
    emb = run("embeddings", products)
    n = len(CASES)

    print(f"{'query':20} {'LIKE':>5} {'tfidf1':>7} {'tfidf3':>7} {'emb1':>6} {'emb3':>6}  embeddings first result")
    for i, (q, must) in enumerate(CASES):
        e = emb[2][i] if emb else (None, None, "")
        print(f"{q:20} {like[i]:>5} {tfidf[2][i][0]:>7} {tfidf[2][i][1]:>7} "
              f"{('-' if e[0] is None else e[0]):>6} {('-' if e[1] is None else e[1]):>6}  {e[2]}")
    print(f"\n{n} queries. plain LIKE: {sum(like)}. TF-IDF: first {tfidf[0]}, top 3 {tfidf[1]}.")
    if emb:
        print(f"Embeddings (MiniLM): first {emb[0]}, top 3 {emb[1]}.")
    else:
        print("Embeddings engine NOT available (install fastembed and let it download the model).")

    out = os.path.join(os.path.dirname(__file__), "smart_search_eval.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["query", "expected_in_name", "like_found", "tfidf_top1", "tfidf_top3",
                    "embed_top1", "embed_top3", "embed_first_result"])
        for i, (q, must) in enumerate(CASES):
            e = emb[2][i] if emb else ("", "", "")
            w.writerow([q, must, like[i], tfidf[2][i][0], tfidf[2][i][1], e[0], e[1], e[2]])
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
