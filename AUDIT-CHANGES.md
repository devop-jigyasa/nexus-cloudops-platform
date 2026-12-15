# Audit follow-up: what changed and what is still open

## Fixed in this version
- App: pydantic-validated cache API, shared async Redis client, route-template metric labels, single worker, optional API key, explicit CORS allow-list, no error-text leaks, 19 tests (99% coverage).
- Docker: Python healthcheck (no curl), `COPY --chown`, `.dockerignore` moved to the build context, single worker.
- Compose: added Prometheus, Alertmanager, Grafana (names now match their configs); Redis password and not published; LocalStack now includes `ec2`.
- Kubernetes/Helm: Redis password mismatch fixed (Redis now requires the same secret), Helm chart now deploys Redis, hardened security contexts, PDB, NetworkPolicy, placeholder secrets only, image name matches what CI publishes.
- CI: Trivy pinned and fails on fixable HIGH/CRITICAL, coverage gate, pip-audit, terraform fmt/validate, kubeconform, container smoke test, push to GHCR on main.
- Terraform: private route table, S3 lifecycle, narrower app SG egress, remote-state status documented.
- Docs: README rewritten to match the code; unsupported "certified" reports replaced with honest ones plus a k6 script.

## Still open (you need to do these)
1. Run `terraform fmt -recursive terraform/` and `terraform init && terraform validate` in both environments. These changes were not executed in the audit environment (no Terraform/Helm there).
2. Run `make k8s-kind` and confirm pods become Ready; commit a screenshot.
3. Run the k6 test and fill in `reports/PERF-2026-01-...md` with real numbers.
4. Check the first CI run; fix anything Trivy flags (e.g. base-image CVEs) rather than lowering the gate.
5. Set `API_KEY` on Render if you do not need the public write demo; update frontend accordingly.
6. After the first push to `main`, make the GHCR package public or add an imagePullSecret.
