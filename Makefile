SHELL := /bin/bash
export AWS_ENDPOINT_URL=http://localhost:4566
export AWS_ACCESS_KEY_ID=test
export AWS_SECRET_ACCESS_KEY=test
export AWS_DEFAULT_REGION=us-east-1
export MLFLOW_TRACKING_URI=http://localhost:5000
export GIT_SHA=$(shell git rev-parse --short HEAD 2>/dev/null || echo dev)
PY=.venv/bin/python

help:            ## list targets
	@grep -E '^[a-z-]+:.*##' Makefile | sed 's/:.*##/ -/'

infra:           ## start Floci, create buckets with Terraform
	docker compose up -d floci && sleep 5
	cd infra && terraform init -input=false && terraform apply -auto-approve

up: infra        ## start the whole platform
	cp gateway/stable.conf gateway/live/default.conf
	docker compose up -d --build postgres mlflow
	@echo "waiting for MLflow..." && until curl -sf localhost:5000/health >/dev/null; do sleep 2; done
	docker compose up -d --build

train:           ## train, gate, promote straight to champion (first model)
	$(PY) src/validate.py && $(PY) src/train.py && $(PY) src/evaluate.py
	$(PY) src/promote.py --stage candidate && $(PY) src/promote.py --stage champion
	docker compose restart api-blue

test:            ## lint + tests
	.venv/bin/ruff check src api tests monitoring && .venv/bin/pytest -q

traffic:         ## send 200 normal quotes through the gateway
	set -a; source .env; set +a; $(PY) monitoring/simulate_traffic.py --n 200

drift-demo:      ## send drifted quotes, then run the drift check
	set -a; source .env; set +a; $(PY) monitoring/simulate_traffic.py --n 500 --shift --seed 21
	$(PY) monitoring/drift.py

rollback:        ## @champion <- @previous, reload API
	$(PY) src/rollback.py && docker compose restart api-blue

tunnel:          ## public HTTPS link to the gateway for the demo
	cloudflared tunnel --url http://localhost:8080

down:            ## stop everything (data volumes kept)
	docker compose --profile canary down
