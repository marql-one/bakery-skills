#!/usr/bin/env python3
"""till-tidy: turn a bakery's till export into one clean row per real product.

UK tills often hold the same product up to four times (eat in / take out, hot / cold)
because of VAT, or one item with a "dining option" on each sale. This script folds those
into one product, keeps real variations (Large / Small), and writes tidy CSVs.

Usage:
    python3 till_tidy.py EXPORT.csv [MORE.csv ...] --out OUT_DIR [--map MAP.csv] [--us-dates]

Standard library only. Reads local files, writes local files, makes no network calls.
"""
import argparse
import csv
import difflib
import os
import re
import sys
from collections import defaultdict
from datetime import datetime

SIMILARITY_THRESHOLD = 0.9

# Words that describe how an item was served or taxed, not what it is.
SERVICE_PATTERNS = [
    r"eat[\s-]*in", r"dine[\s-]*in", r"for[\s-]*here", r"in[\s-]*house", r"sit[\s-]*in",
    r"take[\s-]*out", r"take[\s-]*away", r"to[\s-]*go", r"collection", r"delivery",
    r"hot", r"cold", r"warm", r"heated", r"chilled",
    r"vat", r"zero[\s-]*rated", r"0\s*%", r"20\s*%",
]
SERVICE_RE = re.compile(r"^(?:" + "|".join(SERVICE_PATTERNS) + r")$", re.IGNORECASE)
NAMELESS_ITEMS = {"item", "items", "custom amount", "custom", "open item", "misc", "miscellaneous",
                  "other", "unknown", "no name", "unnamed", "manual", "keyed amount"}
NEUTRAL_VARIATIONS = {"", "regular", "default", "standard", "single", "each", "item", "none"}

COLUMN_ALIASES = {
    "item": ["item", "item name", "product", "product name", "product/option", "menu item", "name", "description"],
    "variation": ["item variation", "price point name", "variation", "variant", "option", "size"],
    "qty": ["qty", "quantity", "items sold", "quantity sold", "units", "count", "sold", "successfulquantity"],
    "refunded": ["items refunded", "refunded qty", "quantity refunded", "returns"],
    "sales": ["net sales", "gross sales", "sales", "sales incl. tax", "sales incl tax", "total", "revenue", "subtotal", "amount"],
    "date": ["date", "sale date", "order date", "business date", "transaction date", "sent date"],
    "time": ["time", "sale time", "order time"],
    "location": ["location", "store", "shop", "site", "outlet", "venue", "branch"],
    "dining": ["dining option", "dining options", "order type", "service type", "fulfilment", "fulfillment"],
}

DATE_FORMATS_UK = ["%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y", "%b %d, %Y"]
DATE_FORMATS_US = ["%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y", "%d %b %Y", "%b %d, %Y"]
TIME_FORMATS = ["%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p", "%I:%M%p"]


class TillTidyError(Exception):
    """Input problem the user has to fix (missing column, unreadable file)."""


# ---------- names ----------

def _is_service_text(text):
    parts = [p for p in re.split(r"[/,&+]|\band\b|\)\s*\(", text) if p.strip()]
    return bool(parts) and all(SERVICE_RE.match(p.strip(" ()[]")) for p in parts)


COPY_SUFFIX_RE = re.compile(r"\s+copy(?:\s*\d+)?$", re.IGNORECASE)
SEPARATOR_RE = re.compile(r"\s+[-–—|/:]\s+")


def _drop_service_brackets(name):
    """Remove '(Eat In)', '[Hot]' and similar wherever they sit in the name."""
    return re.sub(
        r"\s*[(\[]([^()\[\]]*)[)\]]",
        lambda m: "" if _is_service_text(m.group(1)) else " " + m.group(0).strip(),
        name,
    )


def clean_name(raw):
    """Strip VAT / service marks such as '(Eat In)(Hot)' or ' - Take Away' from an item name."""
    original = " ".join(str(raw).split())
    name = original
    changed = True
    while changed and name:
        before = name
        name = COPY_SUFFIX_RE.sub("", name)
        name = " ".join(_drop_service_brackets(name).split())
        separators = list(SEPARATOR_RE.finditer(name))
        if separators and _is_service_text(name[separators[-1].end():]):
            name = name[: separators[-1].start()].rstrip()
        changed = name != before
    return name or original


def product_key(name):
    text = name.casefold().replace("&", " and ")
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


def resolve_product(item, variation):
    """Return (display name, rule) for one till item + variation."""
    base = clean_name(item)
    rule = "service-mark" if base != " ".join(item.split()) else "exact"
    var = " ".join((variation or "").split())
    if var.casefold() in NEUTRAL_VARIATIONS or _is_service_text(var):
        if var and var.casefold() not in NEUTRAL_VARIATIONS:
            rule = "service-mark"
        return base, rule
    return f"{base} ({var})", "variation" if rule == "exact" else rule


# ---------- parsing ----------

def detect_columns(header):
    lowered = {h.strip().casefold(): h for h in header if h}
    cols = {}
    for field, aliases in COLUMN_ALIASES.items():
        cols[field] = next((lowered[a] for a in aliases if a in lowered), None)
    if cols["item"] is None:
        raise TillTidyError(
            f"No item-name column found. Columns seen: {', '.join(header)}. "
            "Rename the product column to 'Item' and run again.")
    return cols


def parse_number(text):
    cleaned = re.sub(r"[^\d.\-]", "", str(text or "").replace(",", ""))
    if cleaned in ("", "-", ".", "-."):
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def parse_date(text, us_dates=False):
    value = str(text or "").strip()
    if not value:
        return None
    candidates = [value, value.split("T")[0], value.split(" ")[0]]
    for fmt in DATE_FORMATS_US if us_dates else DATE_FORMATS_UK:
        for cand in candidates:
            try:
                return datetime.strptime(cand, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
    return None


def parse_time(text):
    value = str(text or "").strip().upper()
    if not value:
        return None
    match = re.search(r"\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AP]M)?", value)
    if not match:
        return None
    for fmt in TIME_FORMATS:
        try:
            parsed = datetime.strptime(match.group(0).strip(), fmt)
            return parsed.hour, parsed.minute
        except ValueError:
            continue
    return None


def parse_hour(text):
    parsed = parse_time(text)
    return parsed[0] if parsed else None


# ---------- reading ----------

def load_manual_map(path):
    if not path:
        return {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fields = {h.strip().casefold(): h for h in reader.fieldnames or []}
        if "till_name" not in fields or "product" not in fields:
            raise TillTidyError("Map file needs two columns: till_name, product")
        return {
            product_key(row[fields["till_name"]]): row[fields["product"]].strip()
            for row in reader if row[fields["till_name"]].strip() and row[fields["product"]].strip()
        }


def read_rows(paths, us_dates):
    """Yield one normalised dict per sale line across all input files."""
    for path in paths:
        try:
            handle = open(path, newline="", encoding="utf-8-sig")
        except OSError as exc:
            raise TillTidyError(f"Cannot open {path}: {exc}") from exc
        with handle:
            reader = csv.DictReader(handle)
            cols = detect_columns(reader.fieldnames or [])
            fallback_location = os.path.splitext(os.path.basename(path))[0] if len(paths) > 1 else ""
            for row in reader:
                item = (row.get(cols["item"]) or "").strip()
                if not item:
                    continue
                yield _normalise_row(row, cols, item, fallback_location, us_dates)


def _get(row, cols, field):
    col = cols.get(field)
    return (row.get(col) or "").strip() if col else ""


def _normalise_row(row, cols, item, fallback_location, us_dates):
    qty = parse_number(_get(row, cols, "qty")) if cols["qty"] else 1.0
    qty -= parse_number(_get(row, cols, "refunded"))
    date_text = _get(row, cols, "date")
    time_parsed = parse_time(_get(row, cols, "time")) or parse_time(date_text if " " in date_text or "T" in date_text else "")
    return {
        "item": item,
        "variation": _get(row, cols, "variation"),
        "qty": qty,
        "sales": parse_number(_get(row, cols, "sales")),
        "date": parse_date(date_text, us_dates),
        "date_raw": date_text,
        "time": time_parsed,
        "location": _get(row, cols, "location") or fallback_location,
    }


# ---------- aggregation ----------

def build_mapping(rows, manual):
    """Map every (till item, variation) pair to a product name."""
    mapping = {}
    for row in rows:
        pair = (row["item"], row["variation"])
        if pair in mapping:
            mapping[pair]["units"] += row["qty"]
            continue
        name, rule = resolve_product(row["item"], row["variation"])
        manual_name = manual.get(product_key(row["item"])) or manual.get(product_key(name))
        if manual_name:
            name, rule = manual_name, "manual"
        mapping[pair] = {"product": name, "rule": rule, "units": row["qty"]}
    _unify_display_names(mapping)
    return mapping


def _unify_display_names(mapping):
    """Pairs whose names differ only in case or punctuation get one display name (the best seller's)."""
    by_key = defaultdict(lambda: defaultdict(float))
    for info in mapping.values():
        by_key[product_key(info["product"])][info["product"]] += info["units"]
    best = {key: max(names.items(), key=lambda kv: kv[1])[0] for key, names in by_key.items()}
    for info in mapping.values():
        info["product"] = best[product_key(info["product"])]


def aggregate(rows, mapping):
    products = defaultdict(lambda: {"units": 0.0, "sales": 0.0, "pairs": set()})
    shops = defaultdict(lambda: {"units": 0.0, "sales": 0.0, "days": set()})
    daily = defaultdict(lambda: {"units": 0.0, "sales": 0.0, "first": None, "last": None})
    hourly = defaultdict(float)
    for row in rows:
        product = mapping[(row["item"], row["variation"])]["product"]
        p = products[product]
        p["units"] += row["qty"]
        p["sales"] += row["sales"]
        p["pairs"].add((row["item"], row["variation"]))
        if row["location"]:
            s = shops[(row["location"], product)]
            s["units"] += row["qty"]
            s["sales"] += row["sales"]
            if row["date"]:
                s["days"].add(row["date"])
        if not row["date"]:
            continue
        d = daily[(row["location"], row["date"], product)]
        d["units"] += row["qty"]
        d["sales"] += row["sales"]
        if row["time"] and row["qty"] > 0:
            d["first"] = min(d["first"] or row["time"], row["time"])
            d["last"] = max(d["last"] or row["time"], row["time"])
            hourly[(row["location"], row["date"], product, row["time"][0])] += row["qty"]
    return products, shops, daily, hourly


def near_duplicates(products):
    names = sorted(products)
    pairs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            score = difflib.SequenceMatcher(None, product_key(a), product_key(b)).ratio()
            if score >= SIMILARITY_THRESHOLD:
                pairs.append((a, b, round(score, 2), products[a]["units"], products[b]["units"]))
    return pairs


# ---------- writing ----------

def _fmt_num(value):
    return f"{value:.2f}".rstrip("0").rstrip(".") if value != int(value) else str(int(value))


def _fmt_time(value):
    return f"{value[0]:02d}:{value[1]:02d}" if value else ""


def _write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def _till_label(item, variation):
    shown = variation and variation.casefold() not in NEUTRAL_VARIATIONS
    return f"{item} [{variation}]" if shown else item


def write_outputs(out_dir, mapping, products, shops, daily, hourly, review):
    os.makedirs(out_dir, exist_ok=True)
    files = []
    _write(os.path.join(out_dir, "products.csv"), ["product", "till_items", "units", "sales", "till_names"], [
        [name, len(p["pairs"]), _fmt_num(p["units"]), _fmt_num(p["sales"]),
         " | ".join(sorted({_till_label(i, v) for i, v in p["pairs"]}))]
        for name, p in sorted(products.items(), key=lambda kv: -kv[1]["units"])
    ])
    if shops:
        _write(os.path.join(out_dir, "sales_by_shop.csv"), ["location", "product", "units", "sales", "days_sold"], [
            [loc, prod, _fmt_num(s["units"]), _fmt_num(s["sales"]), len(s["days"]) or ""]
            for (loc, prod), s in sorted(shops.items(), key=lambda kv: (kv[0][0], -kv[1]["units"]))
        ])
        files.append("sales_by_shop.csv")
    _write(os.path.join(out_dir, "mapping.csv"), ["till_item", "variation", "product", "rule", "units"], [
        [item, var, info["product"], info["rule"], _fmt_num(info["units"])]
        for (item, var), info in sorted(mapping.items(), key=lambda kv: (kv[1]["product"], kv[0]))
    ])
    _write(os.path.join(out_dir, "review.csv"),
           ["product_a", "units_a", "product_b", "units_b", "similarity", "what_to_do"], [
        [a, _fmt_num(ua), b, _fmt_num(ub), s, "If these are the same product, add a line to your map file: till_name,product"]
        for a, b, s, ua, ub in review
    ])
    files += ["products.csv", "mapping.csv", "review.csv"]
    if daily:
        _write(os.path.join(out_dir, "sales_by_day.csv"),
               ["location", "date", "weekday", "product", "units", "sales", "first_sale", "last_sale"], [
                   [loc, date, datetime.strptime(date, "%Y-%m-%d").strftime("%a"), prod,
                    _fmt_num(d["units"]), _fmt_num(d["sales"]), _fmt_time(d["first"]), _fmt_time(d["last"])]
                   for (loc, date, prod), d in sorted(daily.items())
               ])
        files.append("sales_by_day.csv")
    if hourly:
        _write(os.path.join(out_dir, "sales_by_hour.csv"), ["location", "date", "product", "hour", "units"], [
            [loc, date, prod, hour, _fmt_num(units)] for (loc, date, prod, hour), units in sorted(hourly.items())
        ])
        files.append("sales_by_hour.csv")
    return files


# ---------- entry point ----------

def parse_args(argv):
    parser = argparse.ArgumentParser(description="Fold VAT and dining-option duplicates in a till export into real products.")
    parser.add_argument("inputs", nargs="+", help="Till export CSV file(s). One file per shop is fine.")
    parser.add_argument("--out", required=True, help="Folder for the tidy CSVs")
    parser.add_argument("--map", help="Optional CSV with columns till_name,product to force merges")
    parser.add_argument("--us-dates", action="store_true", help="Read 01/02/2026 as 2 January (default: 1 February)")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    manual = load_manual_map(args.map)
    rows = list(read_rows(args.inputs, args.us_dates))
    if not rows:
        raise TillTidyError("No sale lines found in the input file(s).")
    mapping = build_mapping(rows, manual)
    products, shops, daily, hourly = aggregate(rows, mapping)
    review = near_duplicates(products)
    files = write_outputs(args.out, mapping, products, shops, daily, hourly, review)
    bad_dates = sum(1 for r in rows if r["date_raw"] and not r["date"])
    dates = sorted({r["date"] for r in rows if r["date"]})
    nameless = sorted({info["product"] for info in mapping.values() if product_key(info["product"]) in NAMELESS_ITEMS})
    return {
        "date_from": dates[0] if dates else None,
        "date_to": dates[-1] if dates else None,
        "shops": sorted({loc for loc, _ in shops}),
        "nameless": nameless,
        "rows": len(rows),
        "till_items": len(mapping),
        "products": len(products),
        "units": sum(p["units"] for p in products.values()),
        "review_pairs": len(review),
        "unreadable_dates": bad_dates,
        "has_dates": bool(daily),
        "has_times": bool(hourly),
        "files": files,
        "out": args.out,
    }


def _print_report(report):
    print(f"Read {report['rows']} sale lines.")
    if report["date_from"]:
        print(f"Dates: {report['date_from']} to {report['date_to']}.")
    if report["shops"]:
        print(f"Shops: {', '.join(report['shops'])}.")
    print(f"{report['till_items']} till items folded into {report['products']} products.")
    if report["nameless"]:
        print(f"Till items with no real product name: {', '.join(report['nameless'])}. Ask what was sold under them.")
    if report["review_pairs"]:
        print(f"{report['review_pairs']} pairs of names look alike: check review.csv.")
    if report["unreadable_dates"]:
        print(f"{report['unreadable_dates']} lines had a date I could not read (try --us-dates).")
    if not report["has_dates"]:
        print("No dates in this export, so only totals per product were written.")
    elif not report["has_times"]:
        print("No sale times in this export, so first/last sale and hourly files are empty.")
    print(f"Files in {report['out']}: {', '.join(report['files'])}")


if __name__ == "__main__":
    try:
        _print_report(main())
    except TillTidyError as err:
        print(f"till-tidy: {err}", file=sys.stderr)
        sys.exit(1)
