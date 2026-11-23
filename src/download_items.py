"""
Collect UNIQUE ITEMS (not only purchases) from MerRec (mercari-us/merrec, CC BY-NC 4.0)
for chosen top-level categories, with a `sold` flag.

Why: completed purchases (`buy_comp`) are rare, so collecting only them would need hundreds of
shards. Here every item seen in any event (view, like, buy...) is kept once:
  - price = the item's price in the data (asking price; for sold items, the price at purchase)
  - sold  = 1 if the item has a `buy_comp` event in the downloaded shards, else 0

The dataset is split by month (6 folders, ~310 Parquet shards of ~70 MB each); every shard has all
categories mixed, so we download shard by shard, filter, deduplicate and delete the shard.

Usage (from the price_suggest folder):
    python3 src/download_items.py
"""
import os
import pandas as pd
from huggingface_hub import hf_hub_download

REPO = "mercari-us/merrec"
MONTH = "20230501"
CATEGORIES = {"Electronics", "Men", "Women"}
TARGET_PER_CATEGORY = 60_000
MAX_SHARDS = 25
OUT = "data/merrec_items.parquet"
TMP = "data/_tmp"

ITEM_COLUMNS = [
    "item_id", "name", "price",
    "c0_name", "c1_name", "c2_name",
    "brand_name", "item_condition_id", "item_condition_name",
    "size_name", "color", "shipper_name",
]

os.makedirs("data", exist_ok=True)
items = None       # one row per item_id
sold_ids = set()   # item_ids with a completed purchase

for i in range(MAX_SHARDS):
    fname = f"{MONTH}/{i:012d}.parquet"
    path = hf_hub_download(REPO, fname, repo_type="dataset", local_dir=TMP)
    df = pd.read_parquet(path, columns=ITEM_COLUMNS + ["event_id", "stime"])
    os.remove(path)

    df = df[df["c0_name"].isin(CATEGORIES)]
    sold_ids.update(df.loc[df["event_id"] == "buy_comp", "item_id"])

    # first time each item is seen: keep its attributes and the time
    new = (df.sort_values("stime")
             .drop_duplicates("item_id")
             .rename(columns={"stime": "first_seen"})
             [ITEM_COLUMNS + ["first_seen"]])
    items = new if items is None else pd.concat([items, new[~new["item_id"].isin(items["item_id"])]])

    counts = items["c0_name"].value_counts()
    print(f"shard {i}: items so far " + ", ".join(f"{k}={v}" for k, v in counts.items())
          + f" | sold items so far: {len(sold_ids)}")
    if all(counts.get(c, 0) >= TARGET_PER_CATEGORY for c in CATEGORIES):
        break

items["sold"] = items["item_id"].isin(sold_ids).astype(int)
items = items.reset_index(drop=True)
items.to_parquet(OUT, index=False)
print(f"saved {len(items)} items to {OUT} (sold: {items['sold'].sum()})")
