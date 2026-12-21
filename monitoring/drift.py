"""Compare recent quotes (from the API's prediction log in S3) with the training data.

PSI (population stability index) per feature:
  < 0.10 stable · 0.10-0.25 watch · > 0.25 significant drift -> retrain
"""
import argparse
import json
import os
from datetime import date, timedelta

import boto3
import numpy as np
import pandas as pd

THRESHOLD = 0.25
NUMERIC = {"annual_list_price": np.log10}               # compare deal size on a log scale
CATEGORICAL = ["category", "deal_type", "term_years", "region"]


def psi_numeric(ref: pd.Series, cur: pd.Series, bins: int = 10) -> float:
    edges = np.quantile(ref, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    p = np.histogram(ref, edges)[0] / len(ref) + 1e-6
    q = np.histogram(cur, edges)[0] / len(cur) + 1e-6
    return float(np.sum((q - p) * np.log(q / p)))


def psi_categorical(ref: pd.Series, cur: pd.Series) -> float:
    cats = sorted(set(ref.astype(str)) | set(cur.astype(str)))
    p = ref.astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy() + 1e-6
    q = cur.astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy() + 1e-6
    return float(np.sum((q - p) * np.log(q / p)))


def load_recent_predictions(bucket: str, days: int, max_rows: int) -> pd.DataFrame:
    """Read the newest `max_rows` scored quotes from the last `days` days of the S3 log."""
    s3, objs = boto3.client("s3"), []
    for d in range(days):
        prefix = f"predictions/{date.today() - timedelta(days=d)}/"
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
            objs += page.get("Contents", [])
    newest = sorted(objs, key=lambda o: o["LastModified"])[-max_rows:]
    rows = [json.loads(s3.get_object(Bucket=bucket, Key=o["Key"])["Body"].read()) for o in newest]
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", default="data/quotes.csv")
    ap.add_argument("--current", help="CSV of recent quotes (default: read the API log from S3)")
    ap.add_argument("--bucket", default="fairquote-predictions")
    ap.add_argument("--days", type=int, default=1)
    ap.add_argument("--min-rows", type=int, default=100)
    ap.add_argument("--max-rows", type=int, default=500, help="compare only the newest N quotes")
    a = ap.parse_args()

    ref = pd.read_csv(a.reference)
    cur = pd.read_csv(a.current) if a.current else load_recent_predictions(a.bucket, a.days, a.max_rows)
    if len(cur) < a.min_rows:
        print(f"only {len(cur)} recent quotes, need {a.min_rows}: skipping")
        report = {"drift": False, "rows": len(cur), "psi": {}}
    else:
        psi = {c: psi_numeric(f(ref[c]), f(cur[c])) for c, f in NUMERIC.items()}
        psi |= {c: psi_categorical(ref[c], cur[c]) for c in CATEGORICAL}
        drifted = [c for c, v in psi.items() if v > THRESHOLD]
        report = {"drift": bool(drifted), "drifted": drifted, "rows": len(cur),
                  "psi": {c: round(v, 3) for c, v in psi.items()}, "date": str(date.today())}
        for c, v in sorted(psi.items(), key=lambda kv: -kv[1]):
            print(f"{c:20s} PSI {v:6.3f} {'DRIFT' if v > THRESHOLD else ''}")
    json.dump(report, open("drift_report.json", "w"), indent=2)
    if not a.current:
        boto3.client("s3").upload_file("drift_report.json", "fairquote-monitoring",
                                       f"drift/{date.today()}.json")
    if "GITHUB_OUTPUT" in os.environ:                    # hand the answer to the next workflow step
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"drift={'true' if report['drift'] else 'false'}\n")
    print("drift detected:", report["drift"])
