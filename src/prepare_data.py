"""
Build the analysis/model-ready dataset from the raw MerRec downloads.

Inputs (from src/download_items.py and src/download_data.py):
    data/merrec_items.parquet  - unique items seen in any event (3 shards of May 2023)
    data/merrec_sold.parquet   - items with a completed purchase (40 shards of May 2023)

Outputs:
    data/processed/items.parquet      - balanced modelling set with a time-based `split` column
    data/processed/sold_eval.parquet  - items with an observed purchase, kept OUT of training
    data/processed/prepare_log.txt    - counts from every step

Usage (from the price_suggest folder):
    python3 src/prepare_data.py
"""
import os
import numpy as np
import pandas as pd

RAW_ITEMS = "data/merrec_items.parquet"
RAW_SOLD = "data/merrec_sold.parquet"
OUT_DIR = "data/processed"
PER_CATEGORY = 60_000
MIN_PRICE, MAX_PRICE = 3, 2000
SEED = 42

log = []
def note(msg):
    print(msg)
    log.append(msg)

items = pd.read_parquet(RAW_ITEMS)
sold = pd.read_parquet(RAW_SOLD)
note(f"raw items: {len(items)} | raw sold events: {len(sold)}")

# ---- 1. one table of unique items --------------------------------------------------------
sold = (sold.sort_values("stime")
            .drop_duplicates("item_id")
            .rename(columns={"stime": "first_seen"})
            .drop(columns=["event_id"]))
sold_ids = set(sold["item_id"]) | set(items.loc[items["sold"] == 1, "item_id"])
items = items.drop(columns=["sold"])

df = pd.concat([items, sold[~sold["item_id"].isin(items["item_id"])][items.columns]],
               ignore_index=True)
df["seen_bought"] = df["item_id"].isin(sold_ids).astype(int)
note(f"unique items: {len(df)} | with an observed purchase: {df['seen_bought'].sum()}")

# ---- 2. cleaning ---------------------------------------------------------------------------
df["name"] = df["name"].astype(str).str.strip()
before = len(df)
df = df[df["name"].str.len() > 0]
note(f"dropped empty titles: {before - len(df)}")

before = len(df)
df = df[(df["price"] >= MIN_PRICE) & (df["price"] <= MAX_PRICE)]
note(f"dropped prices outside [{MIN_PRICE}, {MAX_PRICE}]: {before - len(df)}")

df["brand_name"] = df["brand_name"].fillna("unknown")
df["c2_name"] = df["c2_name"].fillna("unknown")
df["size_name"] = df["size_name"].fillna("none")
df["color"] = df["color"].fillna("unknown")          # ~92% missing: low value, kept for completeness
df["item_condition_id"] = df["item_condition_id"].astype(int)
before = len(df)
df = df[df["item_condition_id"].between(1, 5)]      # id 0 = condition not set (a handful of rows)
note(f"dropped items without a condition: {before - len(df)}")
cond_names = {1: "New", 2: "Like new", 3: "Good", 4: "Fair", 5: "Poor"}
df["item_condition_name"] = df["item_condition_name"].fillna(df["item_condition_id"].map(cond_names))

# helper columns
df["log_price"] = np.log1p(df["price"])
df["is_new"] = (df["item_condition_id"] == 1).astype(int)          # proxy for "new with tags" (model A')
df["seller_pays_shipping"] = (df["shipper_name"] == "Seller").astype(int)
df = df.drop(columns=["shipper_name"])

# ---- 3. hold out items with an observed purchase (no leakage into training) -----------------
sold_eval = df[df["seen_bought"] == 1].copy()
df = df[df["seen_bought"] == 0].drop(columns=["seen_bought"])
sold_eval = sold_eval.drop(columns=["seen_bought"])
note(f"sold_eval (held out): {len(sold_eval)} -> " +
     ", ".join(f"{k}={v}" for k, v in sold_eval["c0_name"].value_counts().items()))

# ---- 4. balance categories --------------------------------------------------------------------
parts = []
for cat, g in df.groupby("c0_name"):
    n = min(PER_CATEGORY, len(g))
    parts.append(g.sample(n=n, random_state=SEED))
    note(f"{cat}: {len(g)} available -> sampled {n}")
df = pd.concat(parts, ignore_index=True)

# ---- 5. time-based split: earliest 80% train, next 10% val, latest 10% test ------------------
df = df.sort_values(["first_seen", "item_id"]).reset_index(drop=True)
n = len(df)
df["split"] = "train"
df.loc[int(n * 0.8):, "split"] = "val"
df.loc[int(n * 0.9):, "split"] = "test"
for s, g in df.groupby("split", sort=False):
    note(f"split {s}: {len(g)} rows, first_seen {g['first_seen'].min()} .. {g['first_seen'].max()}")

# ---- save ----------------------------------------------------------------------------------
cols = ["item_id", "name", "price", "log_price", "c0_name", "c1_name", "c2_name", "brand_name",
        "item_condition_id", "item_condition_name", "is_new", "size_name", "color",
        "seller_pays_shipping", "first_seen"]
os.makedirs(OUT_DIR, exist_ok=True)
df[cols + ["split"]].to_parquet(f"{OUT_DIR}/items.parquet", index=False)
sold_eval[cols].to_parquet(f"{OUT_DIR}/sold_eval.parquet", index=False)
note(f"saved {OUT_DIR}/items.parquet ({len(df)}) and {OUT_DIR}/sold_eval.parquet ({len(sold_eval)})")
with open(f"{OUT_DIR}/prepare_log.txt", "w") as f:
    f.write("\n".join(log) + "\n")
