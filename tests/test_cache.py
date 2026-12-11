import hashlib
import json

from openfisca_policy_app.engine import ResultCache, cache_key


def ceq_tunisie_formula(content):
    # Formula of ceq_tunisie.moteur.simulation.cle_de_cache (12/12/2026), copied: the Tunisian adapter
    # passes its own content and must keep its keys bit for bit.
    return hashlib.sha256(json.dumps(content, sort_keys=True, default=str).encode()).hexdigest()[:16]


def test_same_formula_as_ceq_tunisie():
    content = {"options": {"millesime": "2021", "calibration": None}, "changements": [("a.b", 0.2)],
               "cascade": {"etages": ["direct"]}, "jeu": "20261211-084320_eb8b6ec"}
    assert cache_key(content) == ceq_tunisie_formula(content)


def test_frozen_keys_of_the_fake_country(country):
    options = country.default_options()
    assert cache_key(country.cache_content(options, {})) == "9ef467d0554893fd"
    assert cache_key(country.cache_content(options, {"taxes.vat.rate": 0.2})) == "3cf5224f7e5440dc"


def test_key_ignores_the_order_of_changes(country):
    options = country.default_options()
    a = country.cache_content(options, {"x": 1, "y": 2})
    b = country.cache_content(options, {"y": 2, "x": 1})
    assert cache_key(a) == cache_key(b)
    assert cache_key(a) != cache_key(country.cache_content(options, {"x": 1, "y": 3}))


def test_result_cache_is_bounded_and_lru():
    cache = ResultCache(size=2)
    cache["a"], cache["b"] = 1, 2
    cache.get("a")
    cache["c"] = 3
    assert "a" in cache and "c" in cache and "b" not in cache and len(cache) == 2
