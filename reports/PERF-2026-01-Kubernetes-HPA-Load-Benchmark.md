# Load Test Plan & Results (template)

> Status: **no results recorded yet.** Earlier versions of this file contained figures that were
> not backed by a reproducible test; they were removed. Fill in the table only with numbers you
> measured, and commit the raw output next to it.

## How to run

1. Start a cluster: `make k8s-kind` (kind + Helm) and install metrics-server (needed by the HPA).
2. Port-forward: `kubectl port-forward svc/nexus-nexus-platform 8000:80`
3. Run the script: `k6 run load-test/k6-smoke.js` (set `BASE_URL` if needed)
4. In another terminal: `kubectl get hpa -w` and `kubectl top pods`
5. Save outputs (k6 summary, HPA watch, Grafana screenshot) into `reports/evidence/`.

## Results

| Date | Environment (laptop/kind/EKS) | Peak RPS | p95 latency | p99 latency | Error rate | HPA replicas (min→max) | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| _TBD_ | | | | | | | |

## Interpretation checklist

- Was the bottleneck the load generator, the app (single worker per pod), or Redis?
- Did the HPA scale on CPU as configured (target 75% CPU / 80% memory, 2–10 replicas)?
- Did `/readyz` keep new pods out of rotation until Redis was reachable?
