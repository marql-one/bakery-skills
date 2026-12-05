---
name: till-tidy
description: Cleans a bakery or café till export (Square, SumUp, Zettle, Toast or any CSV) so each real product appears once. Folds the eat-in / take-out and hot / cold copies that UK VAT rules create, plus dining options and "Copy" duplicates, into one product, keeps real variations such as Whole / Half, and writes sales per product, per shop, per day and per hour. Use when someone shares a till or POS sales export and wants true sales per product, or before comparing what was baked with what sold.
license: MIT
---

# till-tidy

UK bakeries often have every product on the till up to four times: "Cinnamon Bun (Eat In)(Hot)", "(Take Out)(Cold)" and so on, because eat-in food is taxed at 20% and cold takeaway at 0%. Reports then split one product across several lines, so nobody can see how many cinnamon buns really sold. This skill folds them back together.

## What you need from the user

One CSV export from their till. One file per shop is fine; several files can be passed at once.

Best: a line-level export with a date and time on every sale, because it allows per-day and per-hour results.
- Square: Transactions, Export, "Item Detail CSV". An Item Sales report export also works but has no dates.
- Other tills: any product sales export as CSV. If the till only exports Excel, ask the user to save it as CSV.

The columns are found by their names (Item, Qty, Date, Time, Location, Price Point Name, Gross Sales and common alternatives), so the order does not matter.

## Steps

1. Run the script that sits in this skill's own folder (not the user's folder), writing results next to the user's file:

   ```bash
   python3 <this skill's folder>/scripts/till_tidy.py EXPORT.csv --out tidy
   ```

   Add `--us-dates` only if dates are written month first. Several shops: list all files; if a file has no Location column, the file name is used as the shop name.

2. Read the printed summary. It gives the date range, the shops found, and how many till items became how many products. If the dates are not the period the user meant (for example they said "last week"), tell them before going on. If it lists till items with no real product name (such as "item" or "Custom Amount"), tell the owner how many units were sold under them, because those sales cannot be put against any product.

3. Open `tidy/review.csv`. If it is empty, skip to step 5. Otherwise each row is a pair of products whose names look alike. Ask the owner in plain words, one line per pair, for example: "Is 'Pain Au Chocolate' (1 sold) the same thing as 'Pain au Chocolat' (222 sold)?" Do not merge anything yourself.

4. For each pair the owner confirms, add a line to a map file `map.csv` with the header `till_name,product`:
   - `till_name`: the name to fold away, either as it appears on the till or as it appears in `products.csv` (for example `Pain Au Chocolate`).
   - `product`: the name to keep, spelt exactly as in `products.csv` (for example `Pain au Chocolat`).

   Then run step 1 again with `--map map.csv`. The same file merges items with unrelated names, for example `PAC,Pain au Chocolat`.

5. Answer the owner's question from the right file:
   - Per shop: `sales_by_shop.csv`. Lay it out as one line per product with each shop's units side by side and a total.
   - All shops together: `products.csv`.
   - A particular day or weekday: `sales_by_day.csv`.

   Say how many till items were merged, mention any variations kept separate (for example Whole and Half loaves) and offer to combine them, and say where the files are.

## Output files

| File | One row per | Use |
|---|---|---|
| `products.csv` | product | true units and sales across all shops, and which till items were merged |
| `sales_by_shop.csv` | shop, product | units, sales and number of days sold in each shop |
| `sales_by_day.csv` | shop, date, product | units, sales, first and last sale time (needs dates) |
| `sales_by_hour.csv` | shop, date, product, hour | units per hour (needs times) |
| `mapping.csv` | till item | audit trail: every till item, the product it went to and the rule used |
| `review.csv` | look-alike pair | names to check with the owner |

Sales figures are in the till's currency, as exported.

If the owner asks what ran out: a `last_sale` much earlier than usual for that weekday, on a day with normal sales, usually means the product sold out. Treat it as a prompt to ask, not a proof.

## Rules

- Work only on local files. Do not upload the user's data anywhere.
- Never merge two different products on a guess. Real variations (Whole / Half, Large / Small, flavours) stay separate unless the user says otherwise.
- This skill does not give VAT advice. If the user asks whether an item should be 0% or 20%, point them to HMRC VAT Notice 709/1 or their accountant.
- Refunds are subtracted when the export has an "Items Refunded" column.

## About

Made by marql (https://marql.one), which does this every day for bakery chains and then checks each shop's order against what the till sold.
