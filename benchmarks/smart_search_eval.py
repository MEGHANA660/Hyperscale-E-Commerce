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


def main():
    with open(os.path.join(ROOT, "data", "products.json"), encoding="utf-8") as f:
        products = json.load(f)
    index = smart_search.SmartIndex(products)

    rows, top1, top3, like_hits = [], 0, 0, 0
    for query, must in CASES:
        smart = index.search(query, 3)
        s1 = bool(smart) and must in smart[0]["name"].lower()
        s3 = any(must in p["name"].lower() for p in smart)
        like = any(must in p["name"].lower() for p in like_search(products, query))
        top1 += s1
        top3 += s3
        like_hits += like
        rows.append([query, must, int(like), int(s1), int(s3), smart[0]["name"] if smart else ""])

    n = len(CASES)
    print(f"{'query':22} {'LIKE':>5} {'top1':>5} {'top3':>5}  first result")
    for r in rows:
        print(f"{r[0]:22} {'yes' if r[2] else '-':>5} {'yes' if r[3] else '-':>5} {'yes' if r[4] else '-':>5}  {r[5]}")
    print(f"\n{n} queries: plain LIKE found the product for {like_hits}, "
          f"smart search had it first for {top1} and in the top 3 for {top3}.")

    out = os.path.join(os.path.dirname(__file__), "smart_search_eval.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["query", "expected_in_name", "like_found", "smart_top1", "smart_top3", "first_result"])
        w.writerows(rows)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()