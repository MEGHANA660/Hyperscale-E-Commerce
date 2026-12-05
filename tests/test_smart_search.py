"""Smart search: typo, synonym and ranking behaviour, plus the HTTP endpoint."""
import pytest

from test_integration_services import make_db_client

PRODUCTS = [
    {"id": 1, "name": "Over-Ear Wireless Headphones", "category": "Electronics", "description": "bluetooth"},
    {"id": 2, "name": "True Wireless Earbuds", "category": "Electronics", "description": "battery"},
    {"id": 3, "name": "Men's Running Shoes", "category": "Fashion", "description": "sports"},
    {"id": 4, "name": "Vitamin C Face Serum", "category": "Beauty", "description": "skin"},
    {"id": 5, "name": "Laptop Backpack 30L", "category": "Accessories", "description": "travel"},
]


def index():
    import importlib.util, os
    path = os.path.join(os.path.dirname(__file__), "..", "services", "product-service", "app", "smart_search.py")
    spec = importlib.util.spec_from_file_location("smart_search_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.SmartIndex(PRODUCTS)


def names(results):
    return [r["name"] for r in results]


def test_exact_words_rank_first():
    assert names(index().search("face serum"))[0] == "Vitamin C Face Serum"


def test_typo_still_finds_the_product():
    assert names(index().search("headfones"))[0] == "Over-Ear Wireless Headphones"


def test_synonym_reaches_other_names():
    found = names(index().search("earphones"))
    assert "True Wireless Earbuds" in found and "Over-Ear Wireless Headphones" in found


def test_plural_and_extra_words_are_handled():
    assert names(index().search("running sneakers"))[0] == "Men's Running Shoes"


def test_nonsense_returns_nothing():
    assert index().search("zzzzqq") == []


def test_scores_are_sorted_and_between_0_and_1():
    scores = [r["score"] for r in index().search("wireless")]
    assert scores == sorted(scores, reverse=True)
    assert all(0 < s <= 1 for s in scores)


@pytest.mark.integration
def test_endpoint_returns_fresh_price_and_score():
    client, mod = make_db_client("product-service")
    mod.es = None
    mod.redis_client = None
    import app.database as db_mod
    import app.models as models
    db = next(mod.app.dependency_overrides[db_mod.get_db]())
    for p in PRODUCTS:
        db.add(models.Product(id=p["id"], name=p["name"], category=p["category"],
                              description=p["description"], price=100.0 + p["id"], stock=5))
    db.commit()
    try:
        r = client.get("/products/smart-search", params={"q": "headfones"})
        assert r.status_code == 200
        top = r.json()[0]
        assert top["name"] == "Over-Ear Wireless Headphones"
        assert top["price"] == 101.0 and top["score"] > 0
        assert client.get("/products/smart-search", params={"q": " "}).json() == []
    finally:
        db.close()
        mod.app.dependency_overrides.clear()