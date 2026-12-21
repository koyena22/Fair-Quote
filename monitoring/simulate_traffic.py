"""Send realistic quotes to the API. --shift sends 'drifted' quotes for the drift demo."""
import argparse
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from generate_data import generate  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=200)
ap.add_argument("--shift", action="store_true")
ap.add_argument("--seed", type=int, default=99)
ap.add_argument("--url", default="http://localhost:8080/v1/quotes/score")
a = ap.parse_args()

df = generate(a.n, seed=a.seed, shift=a.shift)
ok = 0
for row in df.to_dict("records"):
    body = {k: (bool(v) if k in ("quarter_end", "competitive") else v) for k, v in row.items()}
    body["quoted_discount_pct"] = max(0.0, body.pop("fair_discount_pct") - 5)   # vendors quote a bit high
    body["term_years"] = int(body["term_years"])
    req = urllib.request.Request(a.url, data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "X-API-Key": os.environ["API_KEY"]})
    try:
        urllib.request.urlopen(req, timeout=5)
        ok += 1
    except Exception as e:  # noqa: BLE001
        print("request failed:", e)
print(f"sent {a.n} quotes, {ok} succeeded")
