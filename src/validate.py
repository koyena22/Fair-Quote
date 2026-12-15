"""Fail fast if the data is wrong, before it can train a bad model."""
import sys

import pandas as pd
import pandera.pandas as pa

from generate_data import CATEGORIES, DEAL, REGION

schema = pa.DataFrameSchema(
    {
        "category": pa.Column(str, pa.Check.isin(list(CATEGORIES))),
        "annual_list_price": pa.Column(float, pa.Check.in_range(20_000, 50_000_000)),
        "term_years": pa.Column(int, pa.Check.isin([1, 3, 5])),
        "deal_type": pa.Column(str, pa.Check.isin(list(DEAL))),
        "region": pa.Column(str, pa.Check.isin(list(REGION))),
        "quarter_end": pa.Column(bool),
        "competitive": pa.Column(bool),
        "fair_discount_pct": pa.Column(float, pa.Check.in_range(0, 80)),
    },
    checks=pa.Check(lambda df: len(df) >= 1000, error="need at least 1000 rows"),
    strict=True,      # unexpected extra columns are an error too
    coerce=True,
)

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "data/quotes.csv"
    try:
        schema.validate(pd.read_csv(path), lazy=True)   # lazy = report every problem at once
    except pa.errors.SchemaErrors as err:
        print(err.failure_cases.head(20).to_string())
        sys.exit(f"DATA VALIDATION FAILED for {path}")
    print(f"data OK: {path}")
