# Price suggestion for second-hand listings

**[Live demo](https://pricesuggest-web.vercel.app)** · **[API docs](https://price-suggest-1.onrender.com/docs)**

![Demo](docs/demo.gif)

## 1. TL;DR

- Inspired by Vinted's price suggestion, rebuilt on public Mercari data (180k listings).
- Adding the listing title cuts the error by 14% vs category + brand + condition (RMSLE 0.856 → 0.735), most of all in Electronics (1.014 → 0.833).
- Price tiers are calibrated: 49–50% of real test prices fall between Bargain and Premium, in every category.

## 2. Motivation: what I noticed

I wanted to understand how Vinted's price suggestion works. There's explanation on a selling item page: 
«We look at previously sold items that are similar to yours by category, brand, model, and condition…»

I looked closer at the listing form using browser developer tools. What I observed:

  a. Condition is effectively binary: "new with tags" versus everything else. "New without tags", "Very good", "Good" and "Satisfactory" all give the same suggested price.
  b. Without a brand, there is no suggestion at all.
  c. The title and description are not used, so the suggested price is the same whatever the listing says: phrases like "box only", "for parts" or "sealed" don't change it.

These are just my observations, not a complete study.

**Why this matters:** in my data, these phrases change the price a lot
(Electronics: "box only" ×0.35, "for parts" ×0.50, "with box/sealed" ×1.24),
so ignoring the title leaves a strong signal unused.

**Hypotheses to test:**
1. Full condition matters, not just new vs used.
2. The listing title carries a strong price signal.

## 3. Data

[MerRec](https://huggingface.co/datasets/mercari-us/merrec), the Mercari US marketplace, May 2023, licensed **CC BY-NC 4.0**.
Li et al., *MerRec: A Large-scale Multipurpose Mercari Dataset for Consumer-to-Consumer
Recommendation Systems*, KDD 2025.

**Why Mercari and not Vinted:** Vinted has no public dataset. Mercari is a similar second-hand
marketplace, the data is large and public, and every listing has a title, which is the signal
I wanted to test.

- 180k listings, 60k each for Electronics, Men and Women.
- Split by time: oldest 80% train, next 10% validation, newest 10% test.
- 9.7k items that were actually bought are kept aside (`sold_eval`) and never used for training.

## 4. EDA

| Observation | Hypothesis |
|---|---|
| Price is skewed | train on log1p, metric RMSLE |
| Subcategory separates prices by up to 10× | strong baseline |
| Brand: +15% in phones, 17% unbranded | small gain |
| Good → Poor: price halves everywhere | full condition beats is_new |
| "box only" −65%, "for parts" −50% | title gives the biggest gain |
| Color mostly empty, size weak | almost no gain expected |

Even identical listings agree within ±20% only ~69% of the time, so no model will be perfect.

<img src="docs/product-condition.png" width="600" alt="Median price by condition for the same product">

Price drops at every condition step, not just New vs used.

Details: [`01_eda.ipynb`](notebooks/01_eda.ipynb)

## 5. Models

Each model adds one thing, so I can see what helps.

| Model | Features | RMSLE | Electronics | Men | Women |
|---|---|---|---|---|---|
| Median by subcategory | baseline | 0.962 | 1.080 | 0.877 | 0.917 |
| V | Vinted-like: median of category + brand + new / not new | 0.897 | 1.044 | 0.794 | 0.830 |
| A′ | Ridge: category + brand + new / not new | 0.869 | 1.033 | 0.762 | 0.783 |
| A | A′ with full condition | 0.856 | 1.014 | 0.752 | 0.777 |
| **C** | **A + title (TF-IDF, word pairs)** | **0.735** | **0.833** | **0.666** | **0.696** |

- Full condition helps a little, the title helps a lot. 
- Test set: 0.736, same as validation, so no overfitting.
- Items that actually sold: 0.666. Sold prices are less noisy than asking prices.


Why Ridge: simple, fast, and I can see which words move the price.

<img src="docs/wordcloud.png" width="800" alt="Title words that lower and raise the price">

Title words with the biggest effect in model C: accessories and "box only" lower the price, luxury brands and "signed" raise it.

Details: [`02_models.ipynb`](notebooks/02_models.ipynb)

## 6. Price tiers

The model gives one price, but it's wrong by ~2× on average. So instead I show a range:
I took the model's errors on validation and used the 25% and 75% quantiles per category
for Bargain and Premium.

Checked on test data the model never saw:

| Category | below Bargain | inside | above Premium |
|---|---|---|---|
| Electronics | 0.250 | 0.501 | 0.249 |
| Men | 0.255 | 0.494 | 0.251 |
| Women | 0.261 | 0.492 | 0.248 |

So "half of similar items are listed in this range" is actually true.

## 7. Similar items

TF-IDF on titles, filtered by category, brand and the predicted price range.

Details: [`03_tiers.ipynb`](notebooks/03_tiers.ipynb)

## 8. Limitations

- Mostly asking prices, not sold prices.
- One month, US only, no photos or descriptions.
- Mercari is not Vinted: different users and categories.

Data: MerRec (Mercari), CC BY-NC 4.0. Not affiliated with Vinted or Mercari.
ML code and analysis are mine; the website were built with AI help.
