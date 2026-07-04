# dagster-workspace — self-service Dagster code locations

This repo is the **only surface a data-science team touches** to ship a Dagster
code location. It holds the `dagster-workspace` Helm chart and the per-team
`locations/*.yaml` files. It contains **no** Terraform, IAM, Argo bootstrap, or
cluster machinery — that all lives in the platform repo (`dagster-release`).

## DS teams: you edit exactly one file

Add or update **`locations/<your-team>.yaml`**. That file is a standard upstream
`dagster-user-deployments` deployment entry — normal Dagster YAML:

```yaml
name: signals                 # -> namespace dagster-signals, Service + location_name "signals"
port: 4001
dagsterApiGrpcArgs:
  - -m
  - signals_pipeline.definitions
image:
  repository: 123456789012.dkr.ecr.us-west-2.amazonaws.com/dagster-signals
  tag: "0.1.0"                 # IMMUTABLE — CI rejects mutable tags like 'latest'
  pullPolicy: Always
resources:
  requests: { cpu: "500m", memory: "1Gi" }
```

Open a PR. CI (`validate-locations`) checks required keys + an immutable tag, and
renders the chart. On merge, Argo CD:

- **fans out** — the platform's tenant ApplicationSet reads your file and installs
  the wrapper chart → your gRPC code-server pod in namespace `dagster-<name>`.
- **fans in** — this chart globs `locations/*.yaml` into the workspace ConfigMap
  the Dagster control plane reads, registering your location.

Both halves read the **same** file, so it is the single source of truth.

## What's platform-owned (do NOT edit without platform review)

`Chart.yaml`, `values*.yaml`, `templates/`, `.github/` — the machinery that turns
your one file into a running, registered location. See `CODEOWNERS`.

## How this repo is consumed

- **Fan-in** (registry): the platform's `dagster-workspace` Argo Application renders
  this chart (`path: "."`) from `main`.
- **Fan-out** (pods): the platform's tenant ApplicationSet git-generator reads
  `locations/*.yaml` from `main`.

Both track `main`, so a merged location goes live on the next sync (no pinning).

## Need AWS access from your assets?

The cluster uses **EKS Pod Identity**. If your location's code needs AWS
permissions (S3, Athena, …), the platform adds a Pod Identity association mapping
your namespace's ServiceAccount (`dagster-loc-<name>` in `dagster-<name>`) to an
IAM role — file a platform PR / ticket. Locations that make no AWS calls need
nothing.

## Local check

```sh
helm template . > /dev/null              # render the workspace ConfigMap
python3 .github/scripts/validate_locations.py   # required keys + immutable tags
```
