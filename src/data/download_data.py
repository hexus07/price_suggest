"""
Collect purchased items from MerRec (mercari-us/merrec, CC BY-NC 4.0) for chosen top-level categories.

The dataset is split by MONTH, not by category: 6 folders (20230501 ... 20231001), ~310 Parquet
shards each (~70 MB, ~23 GB per month). Every shard contains all categories, so we download
shards one by one, keep only completed purchases in the categories we want, drop duplicate items,
delete the shard and stop when we have enough rows.

Usage:
    pip install huggingface_hub pandas pyarrow
    python src/download_data.py
"""
import os
import pandas as pd
from huggingface_hub import hf_hub_download

REPO = "mercari-us/merrec"
MONTH = "20230501"                      # change to take shards from another month
CATEGORIES = {"Electronics", "Men", "Women"}  # Electronics = main case; clothing = contrast
TARGET_PER_CATEGORY = 60_000            # stop when every category has at least this many items
MAX_SHARDS = 40                         # hard limit (~3 GB downloaded in total, one at a time)
OUT = "data/merrec_sold.parquet"
TMP = "data/_tmp"

COLUMNS = [
    "event_id", "item_id", "name", "price",
    "c0_name", "c1_name", "c2_name",
    "brand_name", "item_condition_id", "item_condition_name",
    "size_name", "color", "shipper_name", "stime",
]

os.makedirs("data", exist_ok=True)
parts, seen = [], set()

for i in range(MAX_SHARDS):
    fname = f"{MONTH}/{i:012d}.parquet"
    path = hf_hub_download(REPO, fname, repo_type="dataset", local_dir=TMP)
    df = pd.read_parquet(path, columns=COLUMNS)
    os.remove(path)  # keep disk usage low

    df = df[(df["event_id"] == "buy_comp") & (df["c0_name"].isin(CATEGORIES))]
    df = df[~df["item_id"].isin(seen)].drop_duplicates("item_id")
    seen.update(df["item_id"])
    parts.append(df)

    counts = pd.concat(parts)["c0_name"].value_counts()
    print(f"shard {i}: +{len(df)} rows | " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    if all(counts.get(c, 0) >= TARGET_PER_CATEGORY for c in CATEGORIES):
        break

result = pd.concat(parts, ignore_index=True)
result.to_parquet(OUT, index=False)
print(f"saved {len(result)} rows to {OUT}")
