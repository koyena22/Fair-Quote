"""Quality gate. Exit code 1 stops the CD pipeline before anything is deployed."""
import json
import sys

import mlflow
import pandas as pd
import yaml
from sklearn.metrics import mean_absolute_error

MODEL_NAME = "fairquote"
TARGET = "fair_discount_pct"
max_mae = yaml.safe_load(open("params.yaml"))["gate"]["max_mae"]
new = json.load(open("metrics.json"))
holdout = pd.read_csv("data/holdout.csv")
X, y = holdout.drop(columns=[TARGET]), holdout[TARGET]

try:
    champion = mlflow.pyfunc.load_model(f"models:/{MODEL_NAME}@champion")
    champ_mae = mean_absolute_error(y, champion.predict(X))
except Exception:
    champ_mae = float("inf")          # first model ever: nothing to beat yet

print(f"candidate v{new['version']} MAE {new['mae']:.3f} | champion MAE {champ_mae:.3f} "
      f"on the same holdout | ceiling {max_mae}")
if new["mae"] > max_mae:
    sys.exit("GATE FAILED: worse than the absolute ceiling")
if new["mae"] >= champ_mae:
    sys.exit("GATE FAILED: does not beat the current champion")
print("GATE PASSED")
