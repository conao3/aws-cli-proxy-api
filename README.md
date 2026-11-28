<p align="center"><img src="docs/assets/banner.png" alt="aws-cli-proxy-api: Runs CLIProxyAPI on Kubernetes as a container, with API keys and basic auth" width="880"></p>

<p align="center"><strong>Runs CLIProxyAPI on Kubernetes as a container, with API keys and basic auth</strong></p>

<p align="center"><a href="https://github.com/conao3/aws-cli-proxy-api/stargazers"><img src="https://img.shields.io/github/stars/conao3/aws-cli-proxy-api?style=flat" alt="GitHub stars"></a></p>

<p align="center"><a href="#runtime">Runtime</a> | <a href="#required-secrets-manager-keys">Secrets Manager keys</a> | <a href="#build-and-deploy">Build and deploy</a> | <a href="#local-validation">Local validation</a></p>

<h1>aws-cli-proxy-api</h1>

Container and Kubernetes deployment definitions for [CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI) on conao3's `aws-infra-k8s` cluster.

This repository does not vendor CLIProxyAPI source code. It wraps the upstream Docker image and deploys it to the existing Kubernetes infrastructure.

## Runtime

- Upstream image: `eceasy/cli-proxy-api:latest`
- Internal port: `8317`
- Public ingress paths:
  - `/v1` protected by CLIProxyAPI Bearer API keys
  - `/api/provider` protected by HTTP basic authentication before proxying to CLIProxyAPI
- Host:
  - dev: `dev-cli-proxy-api.sancode.dev`
  - prd: `cli-proxy-api.sancode.dev`
- Auth/config/log persistence:
  - config: EFS PVC `cli-proxy-api-config` mounted at `/CLIProxyAPI/config.yaml`
  - config template: Kubernetes Secret `cli-proxy-api-config`, copied into the config PVC only when the PVC has no `config.yaml`
  - auth files: EFS PVC `cli-proxy-api-auths`
  - logs: EFS PVC `cli-proxy-api-logs`

## Required Secrets Manager keys

The deploy build reads `${PREFIX}-secret` and expects:

- `cli-proxy-api-key`: downstream API key for clients
- `cli-proxy-api-management-key`: optional management key for localhost/port-forwarded management API or UI
- `cli-proxy-api-basic-auth-users`: nginx `auth_basic_user_file` content for the public ingress basic authentication proxy

Management remote access is disabled in the rendered config. If `cli-proxy-api-management-key` is empty, `/v0/management/*` stays disabled. Use `kubectl port-forward` plus a management key, or `kubectl exec`, for OAuth and management work.

## Build and deploy

The `aws-infra-k8s` stack creates CodeBuild projects and Step Functions for this repository.

- build: builds the wrapper image and pushes `${PREFIX}-cli-proxy-api:latest`
- deploy: renders the initial config template from Secrets Manager, applies `k8s/cli-proxy-api`, updates the deployment image, and waits for rollout
- the default build base image is `eceasy/cli-proxy-api:latest`, so CodeBuild can populate an empty environment without local ECR pushes

Before the first CodeBuild run, push this repository to the GitHub location referenced by `aws-infra-k8s`: `https://github.com/conao3/aws-cli-proxy-api.git`.

## Local validation

```bash
CLI_PROXY_API_KEY=dummy CLI_PROXY_MANAGEMENT_KEY=dummy python3 scripts/render_config.py > /tmp/config.yaml
kubectl kustomize k8s/cli-proxy-api
```
