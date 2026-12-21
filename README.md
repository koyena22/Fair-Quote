# FairQuote

Predicts the fair-market discount for an IT quote and flags overpriced quotes, with a production-style MLOps platform around the model. Data is synthetic; categories are generic.

## What it shows

| Capability | How |
| --- | --- |
| Reproducible data | DVC-versioned dataset in S3 (Floci), pandera validation |
| Tracked training | MLflow runs + registry with `@champion` / `@candidate` / `@previous` aliases |
| Quality gate | New model must beat the champion on the same holdout rows |
| CI | Lint, tests, smoke training, Terraform on Floci, Trivy image scan |
| CD | Self-hosted runner: train, gate, scan, 10% canary judged by Prometheus, promote |
| Rollback | One-click workflow: `@champion` <- `@previous` |
| Monitoring | Prometheus metrics + alerts, Grafana |
| Drift | Daily PSI check on live quotes; proposes a retraining branch for approval |

## Architecture

GitHub (CI) -> self-hosted runner (CD) -> Docker Compose on the laptop: Floci (S3), Postgres + MLflow, FastAPI blue/green behind Nginx, Prometheus, Grafana.

## Run it

```bash
cp .env.example .env              # set a long random API_KEY
make up                           # whole platform
make train                        # first champion
make traffic                      # send quotes through the gateway
```

| Service | URL |
| --- | --- |
| API docs | http://localhost:8080/docs |
| MLflow | http://localhost:5000 |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |

## Results from a real run

| Event | Result |
| --- | --- |
| Unchanged retrain | Gate refused (MAE 3.237 = 3.237) |
| Feature added (`size_by_category`) | Gate passed, canary passed, v13 promoted |
| Market drift (PSI 0.400 on deal size) | Old model MAE 3.973 -> retrained 3.275, v17 promoted |
| Trivy in CI | Blocked 9 HIGH CVEs in the base image until patched |

See `docs/runbook.md` for operations.
