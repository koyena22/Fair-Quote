import os
import sys

import mlflow
import pytest
from fastapi.testclient import TestClient
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from generate_data import generate  # noqa: E402

GOOD = {"category": "Database software", "annual_list_price": 1_200_000, "quoted_discount_pct": 18,
        "term_years": 1, "deal_type": "Renewal", "region": "North America"}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    df = generate(800, seed=1)
    X = df.drop(columns=["fair_discount_pct"]).astype({"quarter_end": int, "competitive": int})
    cat = ["category", "term_years", "deal_type", "region"]
    model = Pipeline([("prep", ColumnTransformer([("c", OneHotEncoder(handle_unknown="ignore"), cat)],
                                                 remainder="passthrough")), ("r", Ridge())])
    model.fit(X, df["fair_discount_pct"])
    path = str(tmp_path_factory.mktemp("m") / "model")
    mlflow.sklearn.save_model(model, path)
    os.environ.update(MODEL_URI=path, API_KEY="test-key", BAND_P25="-2.6", BAND_P75="3.0",
                      PREDICTION_BUCKET="")
    from main import app
    with TestClient(app) as c:
        yield c


def test_readyz(client):
    assert client.get("/readyz").status_code == 200


def test_requires_api_key(client):
    assert client.post("/v1/quotes/score", json=GOOD).status_code == 401


def test_scores_overpriced_quote(client):
    r = client.post("/v1/quotes/score", json=GOOD, headers={"X-API-Key": "test-key"})
    assert r.status_code == 200
    band = r.json()["fair_discount_pct"]
    assert r.json()["verdict"] == "overpriced"
    assert band["p25"] <= band["mid"] <= band["p75"]


def test_rejects_bad_input(client):
    bad = {**GOOD, "category": "Toasters", "quoted_discount_pct": 120}
    assert client.post("/v1/quotes/score", json=bad, headers={"X-API-Key": "test-key"}).status_code == 422


def test_metrics_exposed(client):
    assert "fairquote_verdicts_total" in client.get("/metrics").text
