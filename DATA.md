# Data card

**Source:** [MerRec](https://huggingface.co/datasets/mercari-us/merrec), the Mercari US marketplace in 2023,
licensed **CC BY-NC 4.0** (non-commercial use with attribution).
Paper: Li et al., *MerRec: A Large-scale Multipurpose Mercari Dataset for Consumer-to-Consumer
Recommendation Systems*, KDD 2025. Raw data is **not** committed (`data/` is in `.gitignore`).

## How it was built

MerRec is an **event log** (views, likes, purchases), split by month into ~310 Parquet shards. Each shard is a
random slice of the whole month, and every event row carries the item's attributes. We only need the
**item attributes**, so each item is kept once, whatever the event type.

1. `src/download_items.py`: 3 shards of May 2023 → every unique item in Electronics / Men / Women (544k).
2. `src/download_data.py`: 40 shards of May 2023 → items with a **completed purchase** (`buy_comp`, 9.7k).
3. `src/prepare_data.py`: cleaning, hold-out, balancing, time split (below).

Rerun everything: `python3 src/download_items.py && python3 src/download_data.py && python3 src/prepare_data.py`.

## Cleaning steps (counts in `data/processed/prepare_log.txt`)
- Merged both downloads into one table of unique items (552k).
- Dropped prices outside $3–$2000 (2,836 rows) and items with condition id 0, i.e. not set (10 rows).
- Missing values: `brand_name` → `"unknown"` (~17%), `c2_name` → `"unknown"`, `size_name` → `"none"`
  (normal for electronics), `color` → `"unknown"` (~92% missing, so it has little value).
- Items with an observed purchase go **only** to `sold_eval.parquet` and never to training (no leakage).
- **Balanced** to 60,000 items per top-level category (Women had 369k, which would dominate).
- **Time-based split** by `first_seen`: the earliest 80% is train, the next 10% val, the latest 10% test.

## Files (`data/processed/`)

| File | Rows | Use |
|---|---|---|
| `items.parquet` | 180,000 (60k per category; train 144k / val 18k / test 18k) | modelling, EDA |
| `sold_eval.parquet` | 9,664 (Women 5.1k, Electronics 2.7k, Men 1.9k) | extra check on items that actually sold |

## Columns

| Column | Meaning |
|---|---|
| `item_id` | item ID |
| `name` | listing title (1–80 chars) |
| `price` | price in USD (the target); `log_price` = `log1p(price)` is what the models train on |
| `c0_name`, `c1_name`, `c2_name` | category, 3 levels (e.g. Electronics > Computers & Laptops > Laptops & netbooks) |
| `brand_name` | brand, or `"unknown"` |
| `item_condition_id`, `item_condition_name` | 1 New, 2 Like new, 3 Good, 4 Fair, 5 Poor |
| `is_new` | 1 if New: a proxy for Vinted's "new with tags" vs everything else (model A′) |
| `size_name` | size, or `"none"` |
| `color` | colour, or `"unknown"` |
| `seller_pays_shipping` | 1 if the seller pays shipping |
| `first_seen` | first time the item appears in the downloaded events |
| `split` | `train` / `val` / `test` (only in `items.parquet`) |

## Limitations (put these in the README)
- **The price is the listed price.** For items with a purchase it is identical to the price at purchase
  (checked on 1,559 overlapping items: 100% equal), but the main set mostly contains items with no
  observed purchase, so it reflects **asking** prices.
- We downloaded a small share of the month's shards, so **"no purchase observed" ≠ "unsold"**. There's no
  sell-through label.
- One month (May 2023), US market, USD; no item descriptions, no photos.
- `first_seen` is when the item first appears in our sample, not the exact listing date.

## Quick facts
- Median price: Electronics $36, Men $35, Women $25.
- Condition "Poor" is much more common in Electronics (2,046) than in Men (205) or Women (67),
  so condition should matter most there. That's the hypothesis to test.
