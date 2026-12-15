"""Train a champion candidate and a challenger, log both to MLflow, keep the best."""
import json
import os
import subprocess

import mlflow
import numpy as np
import pandas as pd
import yaml
from mlflow.models import infer_signature
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, PolynomialFeatures

CATEGORICAL = ["category", "term_years", "deal_type", "region"]
FEATURES = CATEGORICAL + ["annual_list_price", "quarter_end", "competitive"]
TARGET = "fair_discount_pct"
MODEL_NAME = "fairquote"

params = yaml.safe_load(open("params.yaml"))["train"]

# One preprocessing object travels inside the model (no training-serving skew).
log_size = FunctionTransformer(np.log10, feature_names_out="one-to-one")
blocks = [
    ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
    ("size", log_size, ["annual_list_price"]),
    ("flags", "passthrough", ["quarter_end", "competitive"]),
]
if params.get("size_by_category"):
    # Feature engineering: each category gets its own deal-size effect.
    blocks.append(("size_x_cat", Pipeline([
        ("parts", ColumnTransformer([
            ("c", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["category"]),
            ("s", clone(log_size), ["annual_list_price"]),
        ])),
        ("pairs", PolynomialFeatures(degree=2, interaction_only=True, include_bias=False)),
    ]), ["category", "annual_list_price"]))
prep = ColumnTransformer(blocks)
candidates = {
    "ridge": Ridge(alpha=params["ridge_alpha"]),
    "gbm": HistGradientBoostingRegressor(max_iter=params["gbm_max_iter"], random_state=42),
}
# MLflow 3 saves sklearn models with skops, which refuses unknown types unless
# you say you trust them. We built this model ourselves, so we trust its trees.
TRUSTED = {"gbm": ["sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor"]}

df = pd.read_csv("data/quotes.csv")
X = df[FEATURES].astype({"quarter_end": int, "competitive": int, "annual_list_price": float})
y = df[TARGET]
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=params["test_size"], random_state=42)
# Save the holdout so the gate can score the OLD champion on the SAME rows.
X_te.assign(**{TARGET: y_te}).to_csv("data/holdout.csv", index=False)


def git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return os.getenv("GITHUB_SHA", "unknown")


mlflow.set_experiment(MODEL_NAME)
best = None
for name, reg in candidates.items():
    with mlflow.start_run(run_name=name) as run:
        model = Pipeline([("prep", clone(prep)), ("reg", reg)]).fit(X_tr, y_tr)
        pred = model.predict(X_te)
        resid = y_te - pred
        metrics = {
            "mae": mean_absolute_error(y_te, pred),
            # error band: the API returns a P25-P75 fair range from these
            "resid_p25": float(np.quantile(resid, 0.25)),
            "resid_p75": float(np.quantile(resid, 0.75)),
        }
        mlflow.log_params({"model": name, **params})
        mlflow.log_metrics(metrics)
        mlflow.set_tags({"git_sha": git_sha(), "data_rows": len(df)})
        info = mlflow.sklearn.log_model(
            model, name="model", registered_model_name=MODEL_NAME,
            signature=infer_signature(X_te, pred), input_example=X_te.head(2),
            skops_trusted_types=TRUSTED.get(name),
        )
        print(f"{name}: MAE {metrics['mae']:.3f}  -> version {info.registered_model_version}")
        if best is None or metrics["mae"] < best["mae"]:
            best = {"name": name, "mae": metrics["mae"],
                    "version": int(info.registered_model_version), "run_id": run.info.run_id}

json.dump(best, open("metrics.json", "w"), indent=2)
print("best candidate:", best)
