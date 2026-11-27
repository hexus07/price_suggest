"""Price suggestion: three price tiers + similar items. Same logic as notebooks/03_tiers.ipynb.

Artifacts (made in the notebooks):
- artifacts/model_c_train+eval.joblib  Ridge + TF-IDF model C, trained on train + val
- artifacts/suggest_index.joblib       tier quantiles, brands, search pool + its TF-IDF matrix
"""
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=RuntimeWarning)  # spurious numpy/Accelerate matmul warnings

ART = Path(__file__).resolve().parents[1] / "artifacts"
COND_ID = {"New": 1, "Like new": 2, "Good": 3, "Fair": 4, "Poor": 5}

model_C = joblib.load(ART / "model_c_train+eval.joblib")
_index = joblib.load(ART / "suggest_index.joblib")
q = _index["q"]                    # q25 / q75 of log residuals per c0
often_brands = _index["often_brands"]
tfidf = _index["tfidf"]
pool = _index["pool"]              # name, price, item_condition_name, brand_name, cat_key, source
X_pool = _index["X_pool"]
BRAND_LOOKUP = {b.lower(): b for b in often_brands}


def split_cat_key(cat_key):
    """'Men > Pants > Cargo' -> ('Men', 'Pants', 'Cargo'); leaf == c1 means c2 was unknown."""
    c0, c1, leaf = cat_key.split(" > ")
    return c0, c1, ("unknown" if leaf == c1 else leaf)


def tiers(title, cat_key, brand, condition):
    c0, c1, c2 = split_cat_key(cat_key)
    row = pd.DataFrame([{
        "name": title, "c0_name": c0, "c1_name": c1, "c2_name": c2, "cat_key": cat_key,
        "brand_name": brand, "item_condition_id": COND_ID[condition],
    }])
    p = model_C.predict(row)[0]
    return np.expm1(p + q.loc[c0, "q25"]), np.expm1(p), np.expm1(p + q.loc[c0, "q75"])


def similar(title, cat_key, brand=None, k=5, min_sim=0.3, lo=None, hi=None, sold_bonus=0.05):
    query = tfidf.transform([title])
    mask = (pool["cat_key"] == cat_key).values
    if mask.sum() < k:  # rare subcategory -> widen to c1
        prefix = " > ".join(cat_key.split(" > ")[:2]) + " > "
        mask = pool["cat_key"].str.startswith(prefix).values
    if brand is not None:
        m_brand = mask & (pool["brand_name"] == brand).values
        if m_brand.sum() >= k:
            mask = m_brand
    cand = pool[mask][["name", "price", "item_condition_name", "source"]].assign(
        sim=(X_pool[mask] @ query.T).toarray().ravel())
    cand = cand[cand["sim"] >= min_sim]
    if lo is not None:
        cand = cand[cand["price"].between(lo, hi)]
    cand["score"] = cand["sim"] + np.where(cand["source"] == "Sold", sold_bonus, 0)
    return cand.nlargest(k, "score")


def suggest(title, cat_key, condition, brand=None, k=5):
    title = (title or "").strip()
    if not title:
        raise ValueError("title is required")
    if cat_key not in CATEGORIES:
        raise ValueError(f"unknown category: {cat_key}")
    if condition not in COND_ID:
        raise ValueError(f"condition must be one of {list(COND_ID)}")
    brand = BRAND_LOOKUP.get((brand or "").strip().lower(), "other")

    bargain, optimal, premium = tiers(title, cat_key, brand, condition)
    sim = similar(title, cat_key, None if brand == "other" else brand,
                  k=k, lo=bargain / 2, hi=premium * 2)
    return {
        "input": {"title": title, "category": cat_key, "brand": brand, "condition": condition},
        "prices": {"bargain": round(float(bargain), 2),
                   "optimal": round(float(optimal), 2),
                   "premium": round(float(premium), 2)},
        "similar": [{"name": r["name"], "price": float(r["price"]),
                     "condition": r["item_condition_name"], "source": r["source"]}
                    for _, r in sim.iterrows()],
    }


# dropdown data for the form: categories with at least 50 items, top brands per c0
_counts = pool["cat_key"].value_counts()
CATEGORIES = sorted(_counts[_counts >= 50].index)
# the same categories as a tree for three cascading dropdowns:
# {"Women": {"Shoes": [{"label": "Boots", "value": "Women > Shoes > Boots"}, ...]}}
# a leaf equal to c1 means "no subcategory", shown as "General" and listed first
CATEGORY_TREE = {}
for _ck in CATEGORIES:
    _c0, _c1, _leaf = _ck.split(" > ")
    CATEGORY_TREE.setdefault(_c0, {}).setdefault(_c1, []).append(
        {"label": "General" if _leaf == _c1 else _leaf, "value": _ck})
for _subs in CATEGORY_TREE.values():
    for _items in _subs.values():
        _items.sort(key=lambda x: (x["label"] != "General", x["label"]))

BRANDS = {
    c0: [b for b in pool.loc[pool["cat_key"].str.startswith(c0 + " > "), "brand_name"].value_counts().index
         if b in often_brands][:200]
    for c0 in q.index
}
