# Vinted price suggestion: product observations (29.11.2026)

Collected through the "Sell an item" form on vinted.com (US, USD), logged in, **nothing saved or published**.
9 suggestion requests in total.

## What the suggestion request sends

The form calls `upload-form-suggestions/item_price_suggestions` with:
- `category_id`, `brand_id`, `condition_id`
- `attributes`: category-specific fields (sneakers: size, colour, material; laptops: OS, storage,
  RAM, CPU line, screen size, keyboard layout, charger included)
- `image_metadata`

**It does not send the title or the description.**

It returns a `price_range` (`price_from`–`price_to`) and three rounded prices: minimum
(Bargain), midpoint (Optimal) and maximum (Premium). The midpoint is roughly the middle of the range,
so the tiers are a **range, not fixed multipliers** (11/24/38 ≈ 0.46×/1×/1.58×, but 40/58/75 ≈ 0.69×/1×/1.29×).

A second call, `similar_sold_items`, sends the same inputs plus the price range.

## Results

Size, colour, material and laptop specs were left empty in every test.

| # | Category | Brand | Condition (id) | Bargain | Optimal | Premium |
|---|---|---|---|---|---|---|
| 1 | Men > Sneakers | Nike | New with tags (6) | 40 | 58 | 75 |
| 2 | Men > Sneakers | Nike | New without tags (1) | 11 | 24 | 38 |
| 3 | Men > Sneakers | Nike | Very good (2) | 11 | 24 | 38 |
| 4 | Men > Sneakers | Nike | Good (3) | 11 | 24 | 38 |
| 5 | Men > Sneakers | Nike | Satisfactory (4) | 11 | 24 | 38 |
| 6 | Men > Sneakers | none | Very good (2) | — | — | — (no suggestion at all) |
| 7 | Laptops | Apple | New with tags (6) | 10 | 28 | 46 |
| 8 | Laptops | Apple | New without tags (1) | 8 | 18 | 28 |
| 9 | Laptops | Apple | Very good (2) | 8 | 18 | 28 |
| 10 | Laptops | Apple | Good (3) | 8 | 18 | 28 |
| 11 | Laptops | Apple | Satisfactory (4) | 8 | 18 | 28 |

**"Similar sold items" for an Apple laptop in Very good condition** (titles as shown):
- "MacBook Neo Box Only" ($10)
- "Empty box macbook pro" ($10)
- "Empty Box Only - MacBook Air Box - Original Apple Packaging" ($10)
- "Apple MacBook Pro for free" ($12)
- "Empty Box For Apple MacBook Pro 13-inch" ($19)
- "Apple MacBook Pro 13-Inch Original Box Only – A1708" ($20)

## Findings

1. **Condition is effectively binary:** "new with tags" vs everything else. New without tags, Very good,
   Good and Satisfactory give identical prices, in both sneakers and laptops.
2. **No brand → no suggestion.** Brand is a hard requirement.
3. **The title and description are not used**, so the request has no text at all.
4. **Without text, the comparison set gets polluted.** For "Apple + Laptops" most similar sold items are
   **empty MacBook boxes** at $10–20, so a real MacBook is suggested at **$8–28**. The title
   ("Empty box", "Box only") would separate these immediately. This is the strongest argument for adding text.
5. The tiers come from a data-driven price range, not a fixed ±x% (the ratios differ between items).

## Caveats
- One market (US), one day, 11 combinations. It's not a full study.
- Category-specific attributes (size, storage, RAM) were left empty. Filling them may narrow the range.
  That's worth testing by hand.
- The production model may use more signals than are visible in this request.
