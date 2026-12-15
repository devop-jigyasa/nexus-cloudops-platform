<div align="center">

# Nexus CloudOps Platform
### A small FastAPI service wrapped in a complete DevOps toolchain: Docker, CI/CD, Kubernetes + Helm, Terraform (LocalStack/AWS) and Prometheus/Grafana

[![Live Demo](https://img.shields.io/badge/Dashboard-Vercel-566D53?style=for-the-badge&logo=vercel&logoColor=white)](https://nexus-cloudops-platform-app.vercel.app/)
[![API](https://img.shields.io/badge/API-Render_(free_tier)-346170?style=for-the-badge&logo=render&logoColor=white)](https://nexus-cloudops-platform.onrender.com/api/docs)
[![CI](https://github.com/devop-jigyasa/nexus-cloudops-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/devop-jigyasa/nexus-cloudops-platform/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-F9C74F?style=flat-square)](LICENSE)

</div>

## What this project is (and is not)

The application is intentionally small: health/readiness probes, a Redis-backed key/value API and a
Prometheus `/metrics` endpoint. The point of the repository is the **delivery and operations
tooling around it**.

| Area | What is implemented | Not implemented (yet) |
| :--- | :--- | :--- |
| Container | Multi-stage Dockerfile, non-root (UID 10001), Python-based HEALTHCHECK | Image signing, SBOM |
| CI (GitHub Actions) | flake8, black, pytest with 85% coverage gate, pip-audit, `terraform fmt/validate`, `helm lint/template`, kubeconform, Trivy fs + image scan (**fails on fixable HIGH/CRITICAL**), container smoke test, push to GHCR on `main` | Automated deployment (CD) to a cluster |
| Kubernetes | Raw manifests and a Helm chart: rolling updates (`maxUnavailable: 0`), liveness/readiness probes, HPA (CPU 75% / memory 80%, 2-10 pods), hardened security context, PodDisruptionBudget, NetworkPolicy, Redis with password | TLS (cert-manager), GitOps (Argo CD), a persistent Redis |
| Terraform | Modules: VPC (public/private subnets, IGW), security groups, S3 (versioning, SSE, public-access block, lifecycle), IAM. Two environments: `local` (LocalStack) and `aws` | EKS/ECS, ALB, NAT, remote state (documented but disabled) |
| Observability | Prometheus metrics (requests, latency histogram, active connections), alert rules, Alertmanager, Grafana dashboard - all started by `docker compose up` | Alert notification channel (Slack/email), tracing, log aggregation |

> LocalStack community edition emulates only part of AWS, so the `local` environment is a close
> approximation of the `aws` one, not an exact copy.

## Quickstart (local, full stack)

```bash
git clone https://github.com/devop-jigyasa/nexus-cloudops-platform.git
cd nexus-cloudops-platform
docker compose up --build -d
./scripts/verify-stack.sh
```

| Component | URL |
| :--- | :--- |
| Dashboard + API docs | http://localhost:8000 , http://localhost:8000/api/docs |
| Metrics | http://localhost:8000/metrics |
| Prometheus / Alertmanager | http://localhost:9090 , http://localhost:9093 |
| Grafana (admin / `$GRAFANA_PASSWORD`, default `admin`) | http://localhost:3000 |
| LocalStack | http://localhost:4566 |

Redis is protected with a password (`REDIS_PASSWORD`, default `local-dev-redis-pass` for local use only) and is not published to the host.

### Terraform against LocalStack

```bash
cd terraform/environments/local
terraform init && terraform apply
```

### Kubernetes with kind + Helm

```bash
make k8s-kind                    # builds the image, loads it into kind, installs the chart
kubectl get pods,hpa
```

## Configuration

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `REDIS_HOST` / `REDIS_PORT` / `REDIS_PASSWORD` | `localhost` / `6379` / empty | Redis connection |
| `API_KEY` | empty | If set, `POST /api/v1/cache` requires header `X-API-Key` |
| `CORS_ORIGINS` | Vercel demo + localhost | Comma-separated allowed browser origins |
| `LOG_LEVEL`, `ENVIRONMENT` | `INFO`, `production` | Logging / labels |

## Live demo notes

The dashboard is static (Vercel) and calls the API on Render's free tier, which sleeps when idle, so the
first request can take a while; the UI shows a wake-up indicator. The public demo API has no
`API_KEY` set so that the dashboard can write to the cache (keys <=128 chars, values <=1 KB, TTL <=24 h).
There is no Prometheus/Grafana in the hosted demo - use the local stack for that.

## Quality gates

```bash
make app-install && make app-test     # 19 tests
make app-lint
helm lint charts/nexus-platform
trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL .
```

## Design decisions worth discussing

- **One uvicorn worker per container.** Prometheus counters live in process memory; several workers would
  make `/metrics` return one random worker's numbers. Horizontal scaling is done with pods (HPA).
- **Metric labels use the route template** (`/api/v1/cache/{key}`), not the raw path, to keep Prometheus cardinality bounded.
- **Readiness depends on Redis, liveness does not**, so a Redis outage removes pods from the Service without restarting them.
- **Async Redis client with a shared pool**, so the event loop is never blocked by cache calls.

## Reports

[`reports/`](reports/) contains a security posture/known-gaps document, a load-test plan with a k6 script
(results to be filled in once measured) and a FinOps cost *estimate*. None of them is an external audit.

## Roadmap

Deploy to a real cluster from CI (Argo CD or `helm upgrade`), TLS with cert-manager, External Secrets,
remote Terraform state, EKS module, Alertmanager -> Slack, recorded k6 results with Grafana screenshots.

## Author

**Jigyasa** - [@devop-jigyasa](https://github.com/devop-jigyasa) - MIT License
