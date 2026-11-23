# Price Suggestion: project plan

## Objective

Rebuild a marketplace **price recommendation** feature (Bargain / Optimal / Premium tiers
plus similar sold items) from scratch on open data, **evaluate it honestly**, and design how
it would be **A/B tested** in production.

**Research question:**
> Vinted's price suggestion is documented as using **category, brand and condition**.
> In the product, condition seems to matter only as "new with tags" vs everything else
> (even a "not working" laptop gets the same price). **Does adding the listing's text
> (title, description) and full condition improve the suggestion, and in which categories?**

The story for the Vinted recruiter and interview:
> "I noticed your price recommendation barely reacts to condition. I tested on open marketplace
> data whether condition and listing text carry extra price signal. They do, mostly in X, so here's
> a cheap improvement and how I'd A/B test it."

## Goal (deliverables by Thursday 3.12)

| # | Deliverable | Done when |
|---|---|---|
| 0 | Product observations | A table of what Vinted's suggestion does when you change each input (step 0.5) |
| 1 | Ablation study | Models A / A′ / C / D compared on RMSLE, MAE and % within ±20%, overall and per category, with bootstrap CIs |
| 2 | Calibrated tiers | P25 / P50 / P75 per item; about 50% of real test prices fall between P25 and P75 |
| 3 | Similar sold items | 4 nearest listings from the same category, with prices |
| 4 | Live demo | One-page site plus API, deployed on free hosting and usable by anyone with the link |
| 5 | README | Problem, data, approach, results table, A/B test plan, limitations |
| 6 | Demo video | 60–90 s screen recording of the site working |

**Minimum viable version** (if time runs out): deliverables 1, 2, 4 (even as Streamlit), 5, 6.

**Rules:**
- Your own name and design for the site. No Vinted logo, name or copied UI (that would look like
  impersonation). In the README write "inspired by marketplace pricing features such as Vinted's".
- Write the ML code yourself. The landing page can be AI-assisted.

---

## Timeline

| Day | Focus |
|---|---|
| **Sun 29.11** | Rest. Optional: step 0.5 (product observations, ~1 h) + Kaggle download (step 0) |
| **Mon 30.11** | Steps 1–3: data, EDA, baseline, Ridge model |
| **Tue 1.12** | Steps 4–6: tiers, similar items, save artifacts, API with a stub, then the real model |
| **Wed 2.12** | **Eneba interview.** Evening, max 1–2 h: step 7 (landing page) |
| **Thu 3.12** | Steps 8–10: deploy, README,     video |
| **Fri 4.12** | Step 11: LinkedIn connect + message to the recruiter (you send it) |

---

## Step-by-step

### Step 0: Setup (~30 min)
- [ ] Kaggle account. Open **Mercari Price Suggestion Challenge**, read the competition **rules
      and data terms**, accept them yourself, and download `train.tsv` (~1.48M rows, packed as .7z).
- [ ] Project folder:
  ```
  price_suggest/
    data/            # train.tsv (do NOT commit, add to .gitignore)
    notebooks/       # 01_eda.ipynb, 02_model.ipynb
    src/             # features.py, train.py
    api/             # main.py, requirements.txt, Dockerfile
    web/             # index.html, style.css, app.js
    artifacts/       # model files (.joblib), NOT the raw data
    README.md
  ```
- [ ] venv: `pandas scikit-learn scipy joblib fastapi uvicorn` (+ `jupyter`).
- [ ] Private GitHub repo now; make it public on Thursday.

### Step 0.5: Product observations on Vinted (~1 h, before any code)
Do it **by hand in your own account**, in the listing form **without publishing** (drafts only).
No scraping or automation. Write everything into `observations.csv`
(columns: `test, item, field_changed, value, bargain, optimal, premium, notes`) and take screenshots.

Keep everything fixed and change **one field at a time**:
- [ ] **Condition:** all 5 levels, for 4 items: a T-shirt, sneakers, a laptop/phone, a book or toy.
      Is "new with tags" really the only one that moves the price? Is it the same in every category?
- [ ] **Brand:** a known brand vs a small brand vs no brand / "other".
- [ ] **Title and description:** "Nike shoes" vs "Nike Air Max 90 size 42, worn twice".
      Does the suggestion change at all? This is the **core test** for model C.
- [ ] **Other fields:** size, colour, material, number of photos. Does any of them change the price?
- [ ] **Category depth:** a broad vs a very specific category for the same item.
- [ ] **The tiers themselves:** on the screenshot, 15 / 31 / 46 ≈ 0.5× / 1× / 1.5× Optimal.
      Is that ratio **always** the same? If yes, the tiers are fixed multipliers, not data-driven
      ranges, and that becomes a second finding (your tiers adapt to each category's uncertainty).
- [ ] **Similar sold items:** do they match brand, condition and size, or only the category?
- [ ] Find and save the **link to the help-centre page** that says category + brand + condition.

Write 3–5 one-line findings at the end. They become the "Motivation" section of the README.

### Step 1: Load and clean (Mon, ~1 h)
- [ ] `pd.read_csv('data/train.tsv', sep='\t')`. Check `shape`, `dtypes`, `isna().sum()`.
- [ ] Drop rows with `price <= 0`.
- [ ] Fill missing values: `brand_name` → `'unknown'`, `category_name` → `'unknown/unknown/unknown'`,
      `item_description` → `''` (also replace the placeholder `'No description yet'` with `''`).
- [ ] Split `category_name` into `cat1`, `cat2`, `cat3` (`str.split('/', n=2, expand=True)`).
- [ ] **Sample 300k rows** (`random_state=42`) to keep things fast.
- [ ] Split **train 80 / val 10 / test 10**. The test set is touched only once, at the very end.

### Step 2: EDA (Mon, ~1 h). Keep it short and keep the plots for the README
- [ ] Price distribution: raw vs `log1p(price)`. This is why the target is the log.
- [ ] Median price by `cat1`, and by `item_condition_id`.
- [ ] **Key plot:** the median price by condition (1–5) **per top-level category** (`cat1`), normalized
      to condition 1 = 100%. Does the price drop with condition in Electronics but not in Women/Men?
- [ ] Top 15 brands by count and their median price.
- [ ] Price with vs without free `shipping`.
- [ ] Write 3–4 one-line findings, for example "brand is the strongest signal".

### Step 3: Ablation study (Mon–Tue, ~3–4 h). The core of the project
**Metrics** (write each function once; all computed on prices, the model trains on `log1p(price)`):
- **RMSLE**: the main metric, i.e. relative error
- **MAE in $**: "on average off by $X"
- **% within ±20%**: the share of items where the prediction is within 20% of the real price (the business metric)

**Simple baselines** (no ML):
- [ ] B0: the median price per `category_name` (fall back to the global median)
- [ ] B1: the median price of the 20 most similar items by title (kNN), which comes from step 5

**Models**: same split, same model type (`Ridge` on `log1p(price)`); **only the features change**:

| Model | Features | Represents |
|---|---|---|
| **A** | category (cat1–3) + brand + condition (5 levels) | Vinted's **documented** inputs |
| **A′** | category + brand + `is_new_with_tags` (condition == 1) | Vinted's **observed** behaviour |
| **C** | A + `name` TF-IDF | + title text |
| **D** | C + `item_description` TF-IDF + `shipping` | everything |

- Categorical: `OneHotEncoder(handle_unknown='ignore', min_frequency=5)`
- `name`: `TfidfVectorizer(ngram_range=(1,2), max_features=50_000, min_df=3)`
- `item_description`: `TfidfVectorizer(ngram_range=(1,2), max_features=50_000, min_df=5)`
- Build each one as a `ColumnTransformer` + `Ridge` pipeline; tune `alpha` in {1, 3, 10} on val, per model.

- [ ] **Results table** (test set) with RMSLE, MAE and ±20% for B0, B1, A, A′, C, D.
- [ ] **The same table per `cat1`** for the top 3–4 categories (Women, Men, Electronics, Home).
      This is where you'll see **where** condition and text matter.
- [ ] **Bootstrap** of the improvement: 1000 resamples of the test set; on each, compute
      `RMSLE(A) − RMSLE(D)` (and `A − A′`). Report the mean and the 95% interval. If the interval is
      entirely above 0, the improvement is real, not noise.
- [ ] Condition effect in the final model: predict the same few items with condition 1…5 and show how the price moves,
      per category. This mirrors your Vinted observation from step 0.5.
- **Done when** you can fill in this sentence: "Adding X improves ±20% accuracy from __% to __%, mostly in __."

### Step 4: Price tiers (Tue, ~2 h)
Use residual quantiles, a simple form of **conformal prediction**. It's fast, works on top of
any model, and is easy to explain.
Use the best model from step 3 (probably D).
- [ ] On **val**, compute residuals in log space: `r = y_val - pred_val`.
- [ ] For each `cat1`, take the 25th and 75th percentiles of `r` (fall back to global if a
      category has fewer than ~200 rows).
- [ ] For a new item: `P50 = expm1(pred)`, `P25 = expm1(pred + q25[cat1])`, `P75 = expm1(pred + q75[cat1])`.
      Round to nice prices (e.g. nearest 1).
- [ ] Map them to tiers: **Bargain = P25, Optimal = P50, Premium = P75**.
- [ ] **Calibration check on test:** the share of real prices below P25 (target ~25%), between P25 and P75
      (target ~50%) and above P75 (target ~25%). Break it down by `cat1`. This goes in the README.
- [ ] *Stretch:* a LightGBM quantile model on a few dense features + the Ridge prediction, compared with
      the conformal version.

### Step 5: Similar sold items (Tue, ~1 h)
- [ ] `NearestNeighbors(metric='cosine')` on the **name TF-IDF** of the training rows.
- [ ] Per query: find ~50 neighbours, keep the ones in the same `cat1` (and the same brand if there are enough),
      and return the top 4 with `name`, `brand`, `condition` and `price`.
- [ ] To keep the artifact small, index only ~100k training rows.

### Step 6: Save artifacts + API (Tue, ~2 h)
- [ ] `joblib.dump` the fitted pipeline, the Ridge model, the quantile table, and the NN index plus its item table.
      Check the total size and keep it under ~100 MB (lower `max_features` if needed).
- [ ] `api/main.py` (FastAPI):
  - load everything once at startup
  - `POST /predict` takes `{name, description, brand, category, condition, shipping}` and returns
    `{bargain, optimal, premium, similar: [...]}`
  - `GET /health` returns `{"ok": true}`
  - `CORSMiddleware` allowing the landing page's domain
- [ ] **Stub first:** `/predict` returns fixed numbers, so the landing page can be built in parallel.
      Swap in the real model once step 4 is done.
- [ ] Test locally: `uvicorn main:app --reload`, then call it with `curl` or the `/docs` page.

### Step 7: Landing page (Wed evening, AI-assisted is fine)
- [ ] One page: a listing form (title, description, brand, category dropdown, condition, shipping)
      plus a **"Suggest price"** button.
- [ ] Result: **3 tier cards** (Bargain / Optimal / Premium), clickable to fill the price field.
- [ ] **Gradient bar** (red → yellow → green → yellow → red) with the tiers marked and a marker
      that moves as the user types their own price. Copy: "likely to sell fast" / "good price" / "may take longer".
- [ ] "Similar sold items" cards (Mercari has no images, so use text cards).
- [ ] `fetch(API_URL + '/predict', {method: 'POST', ...})` with a loading state, because the free API
      may cold-start for 30–60 s.

### Step 8: Deploy (Thu, ~2 h)
- [ ] **API:** a Hugging Face Space with the Docker SDK. Write a `Dockerfile` that installs requirements,
      copies `api/` and `artifacts/`, and runs `uvicorn main:app --host 0.0.0.0 --port 7860`.
      Use Git LFS for files over 10 MB.
- [ ] **Landing:** GitHub Pages or Vercel. Set `API_URL` to the Space URL and add that domain to CORS.
- [ ] Test it from your phone on mobile data.
- **Fallback** if Docker or CORS eats the day: put the whole thing in **Streamlit** on HF Spaces.

### Step 9: README (Thu, ~1.5 h)
Sections, in this order:
1. **One-line pitch** + demo link + video/GIF at the top
2. **Motivation:** Vinted documents category + brand + condition (link the help page); your findings
   from step 0.5 (the condition table, fixed-multiplier tiers if confirmed). Neutral, curious tone, not criticism.
3. **Research question** (from the top of this plan)
4. **Data:** the Mercari dataset, its size, your sample, prices in USD, and that its condition scale has 5 levels too
5. **Approach:** baselines → ablation A/A′/C/D → conformal tiers → similar items, with a simple diagram
6. **Results:** the ablation table (overall + per category), bootstrap CIs, the condition-effect plot,
   the tier calibration table
7. **Recommendation:** one paragraph, e.g. "Use full condition in Electronics; add title text everywhere",
   with the expected impact
8. **A/B test plan** (below)
9. **Limitations & next steps:** the production system may use more signals than documented; model A only
   approximates it; US data, not EU; no images; no time-to-sale data; LightGBM next
10. How to run it locally

**A/B test plan (copy into the README and fill in):**
- **Hypothesis:** a suggestion that also uses full condition + listing text (model D) increases the
  share of listings sold within 14 days vs the current inputs (model A), without lowering sale prices.
- **Unit and randomization:** by **seller** (so one seller never sees both versions), 50/50.
- **Primary metric:** sell-through within 14 days of listing.
- **Secondary metrics:** time to sale, share of listings with a tier clicked, listing completion rate.
- **Guardrails:** GMV per seller, average sale price (we don't want to just push prices down),
  and how often a seller relists after cutting the price.
- **Duration and size:** run full weeks (2+) to cover weekly seasonality; estimate the sample size from the
  baseline sell-through and the minimum detectable effect (e.g. +1 pp).
- **Risks:** novelty effect, and sellers anchoring on "Bargain" and losing money.

### Step 10: Demo video (Thu, ~45 min)
- [ ] Warm the API first, so there's no cold start on camera.
- [ ] 60–90 s, QuickTime screen recording: fill in an item → tiers appear → click Optimal → the marker
      moves on the bar → similar items. End with the GitHub link on screen.
- [ ] Also export a short GIF for the top of the README.

### Step 11: Outreach (Fri, you send it)
- [ ] Make the repo public and check that the demo link works.
- [ ] LinkedIn: a connection request to the recruiter from the invite, with a short note.
- [ ] The message: 3–4 sentences. Thanks for the test, "I got curious about your price recommendation
      feature and rebuilt it on open data", the demo + repo links, and that you'd love to discuss it.
      No pressure, no asking about results.
- [ ] Also add it to LinkedIn Featured and to your CV's projects.

---

## Cut list (cut in this order if you're behind)
1. LightGBM stretch → skip it
2. Model A′ → skip it (keep A, C, D)
3. Separate landing page + FastAPI → Streamlit only
4. Similar items in the demo → mention them in "next steps" (keep B1 if it's already built)

**Never cut:** the product observations, the ablation table (overall + per category), the bootstrap,
the A/B plan, the README, the video.

## Interview talking points
- **Opening story:** "I noticed the suggestion barely reacts to condition, so I tested whether it should."
  Observation → hypothesis → data → recommendation → A/B test.
- Why same model, different features: to isolate the effect of the features, not the algorithm.
- Why % within ±20%: a metric a product manager understands; RMSLE for the modelling.
- Why bootstrap: to show the improvement isn't noise from one particular test split.
- Why a log target: skewed prices; RMSLE penalizes relative error.
- Why Ridge first: a strong, fast baseline for sparse TF-IDF; easy to explain; it's what top Mercari solutions built on.
- Why tiers from residual quantiles: honest uncertainty, calibrated on held-out data, model-agnostic.
- How you'd know it works in production: the A/B plan, especially the guardrail on sale price.
- What you'd do with Vinted's data: photos (CNN embeddings), real time-to-sale (pick prices by
  the expected days to sell), and seller history.
