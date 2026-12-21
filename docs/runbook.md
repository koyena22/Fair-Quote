# FairQuote runbook

| Situation | Do this | Time |
|---|---|---|
| New model is bad in production | Actions -> rollback -> Run workflow (or `make rollback`) | < 1 min |
| HighErrorRate alert | `docker compose logs --tail 100 api-blue`; if it began after a release, roll back | 5 min |
| ApiDown alert | `docker compose ps`; `docker compose up -d api-blue`; check `curl localhost:5000/health` | 5 min |
| Gateway returns 502 after a restart | `docker compose restart gateway` (Nginx re-resolves the API address) | 1 min |
| Drift detected | Read the drift run's Summary; approve with the command it prints | 2 min |
| CD failed at "Quality gate" | Expected when the new model is not better; production unchanged | none |
| CD failed at "Scan image" | Update the base image or package Trivy names, push again | 15 min |
| Laptop rebooted | `cd ~/fairquote-deploy && make up && docker compose restart gateway` | 3 min |
