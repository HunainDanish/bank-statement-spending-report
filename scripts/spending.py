"""Bank/card statement CSV -> categorised spending report (HTML with charts + CSV summary).

  python spending.py statement.csv [more.csv ...] --out report.html [--rules rules.json]
Auto-detects the date, description and amount columns (single signed Amount, or Debit/Credit columns).
Categories come from rules.json (keyword -> category); unmatched merchants go to "Uncategorised".
Also finds recurring charges (subscriptions) and the biggest merchants. Runs offline; nothing is uploaded.
"""
import argparse
import csv
import html
import json
import re
import statistics
from collections import defaultdict
from datetime import datetime
from pathlib import Path

DEFAULT_RULES = {
    "Groceries": ["grocery", "supermarket", "carrefour", "tesco", "aldi", "lidl", "walmart", "costco", "imtiaz", "metro", "whole foods", "sainsbury"],
    "Eating out": ["restaurant", "cafe", "coffee", "starbucks", "mcdonald", "kfc", "pizza", "burger", "foodpanda", "uber eats", "deliveroo", "doordash", "grubhub"],
    "Transport": ["uber", "careem", "lyft", "bolt", "fuel", "petrol", "shell", "total parco", "pso", "metro card", "parking", "train", "tfl"],
    "Subscriptions": ["netflix", "spotify", "youtube", "prime", "disney", "apple.com", "icloud", "google one", "chatgpt", "openai", "anthropic", "claude", "adobe", "canva", "notion", "github"],
    "Bills & utilities": ["electric", "k-electric", "lesco", "gas", "water", "internet", "ptcl", "jazz", "zong", "telenor", "ufone", "verizon", "at&t", "vodafone", "mobile", "rent"],
    "Shopping": ["amazon", "daraz", "aliexpress", "ebay", "ikea", "h&m", "zara", "khaadi", "store", "mall"],
    "Health": ["pharmacy", "hospital", "clinic", "doctor", "dental", "gym", "fitness"],
    "Travel": ["airline", "airways", "emirates", "pia", "booking.com", "airbnb", "hotel", "expedia"],
    "Cash & transfers": ["atm", "cash withdrawal", "transfer", "ibft", "raast", "easypaisa", "jazzcash", "wise", "paypal", "venmo", "zelle"],
    "Fees & charges": ["fee", "charge", "interest", "fed", "tax", "excise"],
}
DATE_FMTS = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y", "%d-%b-%Y", "%d %B %Y",
             "%b %d, %Y", "%Y/%m/%d", "%d/%m/%y", "%m/%d/%y", "%d-%b-%y"]
PALETTE = ["#2563eb", "#16a34a", "#ea580c", "#9333ea", "#0891b2", "#dc2626", "#ca8a04", "#4f46e5", "#db2777", "#65a30d", "#64748b"]


def num(s):
    s = (s or "").strip()
    if not s:
        return None
    neg = s.startswith("-") or s.startswith("(") or s.upper().endswith("DR")
    s = re.sub(r"[^\d.,]", "", s)
    if s.count(",") and s.count(".") == 0 and re.search(r",\d{2}$", s):
        s = s.replace(".", "").replace(",", ".")  # 1.234,56 european
    s = s.replace(",", "")
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def pick(cols, *names):
    low = {c.lower().strip(): c for c in cols}
    for n in names:
        for lc, c in low.items():
            if n in lc:
                return c
    return None


def load(path, dayfirst):
    raw = Path(path).read_text(encoding="utf-8-sig", errors="ignore").splitlines()
    start = next((i for i, l in enumerate(raw) if re.search(r"date", l, re.I) and l.count(",") + l.count(";") >= 2), 0)
    dialect = ";" if raw[start].count(";") > raw[start].count(",") else ","
    rows = list(csv.DictReader(raw[start:], delimiter=dialect))
    cols = rows[0].keys() if rows else []
    dc = pick(cols, "transaction date", "posting date", "value date", "date")
    desc = pick(cols, "description", "narration", "details", "merchant", "payee", "particulars", "memo", "name")
    amt = pick(cols, "amount")
    deb = pick(cols, "debit", "withdrawal", "paid out", "money out")
    cred = pick(cols, "credit", "deposit", "paid in", "money in")
    if not dc or not desc or not (amt or deb):
        raise SystemExit(f"{path}: couldn't find date/description/amount columns in {list(cols)}")
    fmts = DATE_FMTS if dayfirst else [f for f in DATE_FMTS if f.startswith("%m")] + DATE_FMTS
    out = []
    for r in rows:
        d = None
        for f in fmts:
            try:
                d = datetime.strptime((r.get(dc) or "").strip(), f).date()
                break
            except ValueError:
                pass
        if not d:
            continue
        if amt and not deb:
            v = num(r.get(amt))
        else:
            dv, cv = num(r.get(deb)), num(r.get(cred)) if cred else None
            v = -abs(dv) if dv else (abs(cv) if cv else None)
        if v is None:
            continue
        out.append({"date": d, "desc": " ".join((r.get(desc) or "").split()), "amount": v})
    return out


def merchant(desc):
    d = desc.lower()
    d = re.sub(r"\b(pos|card|purchase|debit|visa|mastercard|contactless|payment|txn|ref|online|ecom)\b", " ", d)
    d = re.sub(r"[\d#*/:_\-]+", " ", d)
    return " ".join([w for w in d.split() if len(w) > 1][:3]).strip() or desc.lower()[:20]


def categorise(desc, rules):
    d = desc.lower()
    for cat, kws in rules.items():
        if any(re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z])", d) for k in kws):
            return cat
    return "Uncategorised"


def recurring(tx):
    by = defaultdict(list)
    for t in tx:
        if t["amount"] < 0:
            by[merchant(t["desc"])].append(t)
    subs = []
    for m, ts in by.items():
        months = {(t["date"].year, t["date"].month) for t in ts}
        if len(months) < 2:
            continue
        amts = [-t["amount"] for t in ts]
        med = statistics.median(amts)
        if med and max(abs(a - med) for a in amts) / med <= 0.15:
            gaps = [(b["date"] - a["date"]).days for a, b in zip(sorted(ts, key=lambda x: x["date"]), sorted(ts, key=lambda x: x["date"])[1:])]
            if gaps and 25 <= statistics.median(gaps) <= 35:
                subs.append((m, med, len(ts), max(t["date"] for t in ts)))
    return sorted(subs, key=lambda x: -x[1])


def bar_svg(items, w=560, color="#2563eb"):
    if not items:
        return ""
    mx = max(v for _, v in items) or 1
    h = 26 * len(items)
    out = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img">']
    for i, (k, v) in enumerate(items):
        bw = (w - 230) * v / mx
        out.append(f'<text x="0" y="{i*26+17}" font-size="13">{html.escape(k[:24])}</text>'
                   f'<rect x="170" y="{i*26+5}" width="{bw:.1f}" height="16" rx="3" fill="{color}"/>'
                   f'<text x="{176+bw:.1f}" y="{i*26+17}" font-size="12" fill="#475569">{v:,.0f}</text>')
    return "".join(out) + "</svg>"


def month_svg(months, w=560, h=180):
    if not months:
        return ""
    keys = sorted(months)
    mx = max(max(months[k]["out"], months[k]["in"]) for k in keys) or 1
    bw = (w - 40) / len(keys)
    out = [f'<svg viewBox="0 0 {w} {h+30}" width="100%" role="img">']
    for i, k in enumerate(keys):
        x = 30 + i * bw
        for j, (key, col) in enumerate((("in", "#16a34a"), ("out", "#dc2626"))):
            bh = h * months[k][key] / mx
            out.append(f'<rect x="{x + j*bw*0.4 + bw*0.1:.1f}" y="{h-bh:.1f}" width="{bw*0.38:.1f}" height="{bh:.1f}" fill="{col}"/>')
        out.append(f'<text x="{x + bw*0.5:.1f}" y="{h+18}" font-size="11" text-anchor="middle">{k}</text>')
    return "".join(out) + "</svg>"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="+")
    ap.add_argument("--out", default="spending-report.html")
    ap.add_argument("--rules", help="JSON {category: [keywords]}; merged over the defaults")
    ap.add_argument("--us-dates", action="store_true")
    ap.add_argument("--currency", default="")
    a = ap.parse_args()
    rules = dict(DEFAULT_RULES)
    if a.rules and Path(a.rules).exists():
        for k, v in json.loads(Path(a.rules).read_text(encoding="utf-8")).items():
            rules = {k: [x.lower() for x in v], **{c: kw for c, kw in rules.items() if c != k}}
    tx = []
    for f in a.csv:
        tx += load(f, not a.us_dates)
    seen = set()
    tx = [t for t in sorted(tx, key=lambda t: t["date"]) if not ((k := (t["date"], t["desc"], t["amount"])) in seen or seen.add(k))]
    for t in tx:
        t["category"] = categorise(t["desc"], rules) if t["amount"] < 0 else "Income"
    spend = [t for t in tx if t["amount"] < 0]
    total_out = -sum(t["amount"] for t in spend)
    total_in = sum(t["amount"] for t in tx if t["amount"] > 0)
    cats = defaultdict(float)
    for t in spend:
        cats[t["category"]] += -t["amount"]
    merch = defaultdict(float)
    for t in spend:
        merch[merchant(t["desc"])] += -t["amount"]
    months = defaultdict(lambda: {"in": 0.0, "out": 0.0})
    for t in tx:
        months[t["date"].strftime("%Y-%m")]["in" if t["amount"] > 0 else "out"] += abs(t["amount"])
    subs = recurring(tx)
    uncats = defaultdict(float)
    for t in spend:
        if t["category"] == "Uncategorised":
            uncats[merchant(t["desc"])] += -t["amount"]
    big = sorted(spend, key=lambda t: t["amount"])[:10]
    cur = a.currency + " " if a.currency else ""
    span = f"{tx[0]['date']} to {tx[-1]['date']}" if tx else ""
    nmonths = max(1, len(months))

    cat_items = sorted(cats.items(), key=lambda x: -x[1])
    summ = Path(a.out).with_suffix(".csv")
    with open(summ, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "description", "amount", "category"])
        for t in tx:
            w.writerow([t["date"], t["desc"], f"{t['amount']:.2f}", t["category"]])

    rows = lambda items: "".join(f"<tr><td>{html.escape(str(k))}</td><td class=n>{cur}{v:,.2f}</td><td class=n>{v/total_out*100 if total_out else 0:.1f}%</td></tr>" for k, v in items)
    doc = f"""<!doctype html><meta charset=utf-8><title>Spending report</title>
<style>body{{font:15px system-ui,Segoe UI,sans-serif;max-width:900px;margin:32px auto;padding:0 20px;color:#0f172a}}
h1{{margin-bottom:4px}}.sub{{color:#64748b}}.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:20px 0}}
.k{{background:#f1f5f9;border-radius:10px;padding:14px}}.k b{{display:block;font-size:22px}}table{{border-collapse:collapse;width:100%;margin:8px 0 24px}}
td,th{{border-bottom:1px solid #e2e8f0;padding:6px 8px;text-align:left}}.n{{text-align:right;font-variant-numeric:tabular-nums}}
section{{margin:28px 0}}</style>
<h1>Spending report</h1><div class=sub>{span} · {len(tx)} transactions · generated offline</div>
<div class=kpis><div class=k>Money in<b>{cur}{total_in:,.0f}</b></div><div class=k>Money out<b>{cur}{total_out:,.0f}</b></div>
<div class=k>Net<b>{cur}{total_in-total_out:,.0f}</b></div><div class=k>Avg spend / month<b>{cur}{total_out/nmonths:,.0f}</b></div></div>
<section><h2>Where the money went</h2>{bar_svg(cat_items[:11])}<table><tr><th>Category<th class=n>Spent<th class=n>Share</tr>{rows(cat_items)}</table></section>
<section><h2>Month by month</h2><div class=sub>green = in, red = out</div>{month_svg(months)}</section>
<section><h2>Recurring charges (likely subscriptions)</h2><table><tr><th>Merchant<th class=n>Each<th class=n>Times<th>Last charged</tr>
{"".join(f"<tr><td>{html.escape(m)}</td><td class=n>{cur}{v:,.2f}</td><td class=n>{n}</td><td>{d}</td></tr>" for m, v, n, d in subs) or "<tr><td colspan=4>none found</td></tr>"}</table>
<div class=sub>Yearly cost of these: {cur}{sum(v for _, v, _, _ in subs)*12:,.0f}</div></section>
<section><h2>Top merchants</h2>{bar_svg(sorted(merch.items(), key=lambda x: -x[1])[:10], color="#9333ea")}</section>
<section><h2>Biggest single payments</h2><table>{"".join(f"<tr><td>{t['date']}</td><td>{html.escape(t['desc'][:60])}</td><td class=n>{cur}{-t['amount']:,.2f}</td></tr>" for t in big)}</table></section>
<section><h2>Uncategorised ({cur}{sum(uncats.values()):,.0f})</h2><table>{rows(sorted(uncats.items(), key=lambda x: -x[1])[:25])}</table></section>"""
    Path(a.out).write_text(doc, encoding="utf-8")
    print(f"{len(tx)} transactions, {span}\nin {total_in:,.2f}  out {total_out:,.2f}  net {total_in-total_out:,.2f}")
    for k, v in cat_items:
        print(f"  {k:20s} {v:12,.2f}  {v/total_out*100 if total_out else 0:5.1f}%")
    print(f"recurring: {len(subs)}  ({', '.join(m for m, *_ in subs[:8])})")
    print(f"uncategorised merchants: {len(uncats)} -> add keywords to rules.json")
    print(f"wrote {a.out} and {summ}")


if __name__ == "__main__":
    main()
