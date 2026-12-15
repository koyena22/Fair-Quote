"""FairQuote scoring API."""
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import boto3
import mlflow
import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException
from mlflow import MlflowClient
from prometheus_client import Counter
from prometheus_fastapi_instrumentator import Instrumentator

from schemas import Band, QuoteIn, ScoreOut
from settings import settings

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("fairquote")
VERDICTS = Counter("fairquote_verdicts_total", "Scored quotes by verdict", ["verdict"])
STATE: dict = {}


def load_model() -> None:
    """Load @champion and its error band once at start-up, not per request."""
    STATE["model"] = mlflow.pyfunc.load_model(settings.model_uri)
    STATE["version"], p25, p75 = "local", settings.band_p25, settings.band_p75
    if settings.model_uri.startswith("models:/") and "@" in settings.model_uri:
        name, alias = settings.model_uri.removeprefix("models:/").split("@")
        client = MlflowClient()
        mv = client.get_model_version_by_alias(name, alias)
        metrics = client.get_run(mv.run_id).data.metrics
        STATE["version"] = mv.version
        p25 = metrics["resid_p25"] if p25 is None else p25
        p75 = metrics["resid_p75"] if p75 is None else p75
    STATE["band"] = (p25 or -2.6, p75 or 3.0)
    log.info(json.dumps({"event": "model_loaded", "version": STATE["version"]}))


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_model()
    yield


app = FastAPI(title="FairQuote", version="1.0.0", lifespan=lifespan)
Instrumentator().instrument(app).expose(app)           # GET /metrics for Prometheus


def require_key(x_api_key: str = Header(default="")) -> None:
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=401, detail="invalid or missing X-API-Key")


@app.get("/healthz")                                    # process is alive
def healthz():
    return {"status": "ok"}


@app.get("/readyz")                                     # model is loaded, safe to send traffic
def readyz():
    if "model" not in STATE:
        raise HTTPException(status_code=503, detail="model not loaded")
    return {"status": "ready", "model_version": STATE["version"]}


@app.post("/v1/quotes/score", response_model=ScoreOut, dependencies=[Depends(require_key)])
def score(q: QuoteIn) -> ScoreOut:
    start, rid = time.perf_counter(), uuid.uuid4().hex[:12]
    row = pd.DataFrame([{
        "category": q.category.value, "term_years": q.term_years, "deal_type": q.deal_type.value,
        "region": q.region.value, "annual_list_price": q.annual_list_price,
        "quarter_end": int(q.quarter_end), "competitive": int(q.competitive),
    }])
    mid = float(STATE["model"].predict(row)[0])
    lo, hi = max(0.0, mid + STATE["band"][0]), mid + STATE["band"][1]
    if q.quoted_discount_pct < lo:
        verdict = "overpriced"
    elif q.quoted_discount_pct > hi:
        verdict = "better_than_fair"
    else:
        verdict = "fair"
    overspend = max(0.0, q.annual_list_price * (mid - q.quoted_discount_pct) / 100)
    VERDICTS.labels(verdict).inc()
    record = {**row.iloc[0].to_dict(), "quoted_discount_pct": q.quoted_discount_pct,
              "predicted_mid": round(mid, 2), "verdict": verdict, "model_version": STATE["version"],
              "request_id": rid, "ts": datetime.now(timezone.utc).isoformat()}
    log_prediction(record)
    log.info(json.dumps({"event": "scored", "request_id": rid, "verdict": verdict,
                         "ms": round((time.perf_counter() - start) * 1000, 1)}))
    return ScoreOut(verdict=verdict, fair_discount_pct=Band(p25=round(lo, 1), mid=round(mid, 1), p75=round(hi, 1)),
                    annual_overspend_usd=round(overspend), model_version=str(STATE["version"]), request_id=rid)


def log_prediction(record: dict) -> None:
    """Store every scored quote in S3 for the drift job. Logging must never break scoring."""
    if not settings.prediction_bucket:
        return
    try:
        key = f"predictions/{record['ts'][:10]}/{record['request_id']}.json"
        boto3.client("s3").put_object(Bucket=settings.prediction_bucket, Key=key,
                                      Body=json.dumps(record, default=str))
    except Exception as e:  # noqa: BLE001
        log.warning(json.dumps({"event": "prediction_log_failed", "error": str(e)}))
