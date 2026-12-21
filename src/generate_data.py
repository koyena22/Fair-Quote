"""Generate SYNTHETIC IT quotes with realistic pricing rules."""
import argparse

import numpy as np
import pandas as pd
import yaml

CATEGORIES = {  # category: (base fair discount %, extra discount per 10x deal size)
    "Enterprise SaaS": (22, 4.0),
    "Database software": (35, 5.0),
    "Network hardware": (42, 4.5),
    "Servers and storage": (38, 4.0),
    "Cloud commit": (12, 3.0),
    "Productivity suite": (15, 2.5),
    "Security software": (28, 4.0),
    "IT services": (10, 2.0),
}
TERM = {1: 0.0, 3: 4.0, 5: 7.0}
DEAL = {"New purchase": 3.0, "Renewal": -4.0, "Expansion": 1.0}
REGION = {"North America": 0.0, "EMEA": -1.5, "APAC": -2.5}


def generate(rows: int, seed: int, shift: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cat = rng.choice(list(CATEGORIES), rows)
    price = np.exp(rng.normal(np.log(400_000), 1.1, rows)).clip(25_000, 20_000_000)
    if shift:  # "the market changed": bigger deals, more renewals
        price = (price * 1.8).clip(25_000, 40_000_000)
    term = rng.choice([1, 3, 5], rows, p=[0.4, 0.45, 0.15])
    deal = rng.choice(list(DEAL), rows, p=[0.25, 0.6, 0.15] if shift else [0.4, 0.4, 0.2])
    region = rng.choice(list(REGION), rows, p=[0.55, 0.3, 0.15])
    quarter_end = rng.random(rows) < 0.3
    competitive = rng.random(rows) < 0.35
    base = np.array([CATEGORIES[c][0] for c in cat])
    size = np.array([CATEGORIES[c][1] for c in cat]) * np.log10(price / 100_000)
    y = (base + size + np.array([TERM[t] for t in term]) + np.array([DEAL[d] for d in deal])
         + np.array([REGION[r] for r in region]) + 3.5 * quarter_end + 5.0 * competitive
         + rng.normal(0, 4.0, rows))
    if shift:  # ...and the rules changed too: cloud vendors now give 8 points more
        y = y + 8.0 * (cat == "Cloud commit")
    return pd.DataFrame({
        "category": cat, "annual_list_price": price.round(-2), "term_years": term,
        "deal_type": deal, "region": region, "quarter_end": quarter_end,
        "competitive": competitive, "fair_discount_pct": y.clip(0, 75).round(1),
    })


if __name__ == "__main__":
    p = yaml.safe_load(open("params.yaml"))["data"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=p["rows"])
    ap.add_argument("--seed", type=int, default=p["seed"])
    ap.add_argument("--shift", action="store_true", help="simulate market drift")
    ap.add_argument("--out", default="data/quotes.csv")
    a = ap.parse_args()
    df = generate(a.rows, a.seed, a.shift)
    df.to_csv(a.out, index=False)
    print(f"wrote {len(df)} rows to {a.out}")
