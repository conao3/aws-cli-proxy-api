<p align="center"><img src="docs/assets/banner.png" alt="aws-cli-proxy-api: Runs CLIProxyAPI on Kubernetes as a container, with API keys and basic auth" width="880"></p>

<p align="center"><strong>Runs CLIProxyAPI on Kubernetes as a container, with API keys and basic auth</strong></p>

<p align="center"><a href="https://github.com/conao3/aws-cli-proxy-api/stargazers"><img src="https://img.shields.io/github/stars/conao3/aws-cli-proxy-api?style=flat" alt="GitHub stars"></a></p>

<p align="center"><a href="#runtime">Runtime</a> | <a href="#required-secrets-manager-keys">Secrets Manager keys</a> | <a href="#build-and-deploy">Build and deploy</a> | <a href="#local-validation">Local validation</a></p>

<h1>aws-cli-proxy-api</h1>

Container and Kubernetes deployment definitions for [CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI).

This repository does not vendor CLIProxyAPI source code. It wraps the upstream Docker image and deploys it to the existing Kubernetes infrastructure.

## Runtime

- Upstream image: `eceasy/cli-proxy-api:latest`
- Internal port: `8317`
- Public ingress paths:
  - `/v1` protected by CLIProxyAPI Bearer API keys
  - `/api/provider` protected by HTTP basic authentication before proxying to CLIProxyAPI
- The Kubernetes Service sends both paths to the nginx sidecar, which proxies to CLIProxyAPI on the same pod.
- Persistent storage:
  - config: the `cli-proxy-api-config` PVC is mounted at `/CLIProxyAPI/config.yaml`. The init container installs the Secret template only when the PVC does not have a non-empty config file.
  - OAuth files: the `cli-proxy-api-auths` PVC is mounted at `/root/.cli-proxy-api`.
  - logs: the `cli-proxy-api-logs` PVC is mounted at `/CLIProxyAPI/logs`.

The app has a startup probe before readiness and liveness checks begin. The pod does not mount a service account token; all containers use the runtime's default seccomp profile, prohibit privilege escalation, and drop the `NET_RAW` capability. The app still uses the upstream image's root-oriented paths and writable volumes. Moving to non-root or read-only containers requires testing the upstream images and existing volume ownership first.

## Required Secrets Manager keys

The deploy build reads `${PREFIX}-secret` and expects:

- `cli-proxy-api-key`: downstream API key for clients
- `cli-proxy-api-management-key`: optional management key for localhost/port-forwarded management API or UI
- `cli-proxy-api-basic-auth-users`: nginx `auth_basic_user_file` content for the public ingress basic authentication proxy

The downstream API key and nginx users file must be non-empty strings. List one `username:password-hash` per line; optional trailing comments in htpasswd format and full-line comments are supported. The renderer checks syntax and duplicate usernames, not whether nginx supports a particular hash. A configured management key must be a string.

Management remote access is disabled in the rendered config. If `cli-proxy-api-management-key` is empty, `/v0/management/*` stays disabled. Use `kubectl port-forward` plus a management key, or `kubectl exec`, for OAuth and management work.

## Build and deploy

The `aws-infra-k8s` stack creates CodeBuild projects and Step Functions for this repository.

- build: builds the wrapper image and pushes `${PREFIX}-cli-proxy-api:latest`
- deploy: validates the rendered config, basic-auth file, and Kubernetes input before writing Kubernetes resources, applies the prepared manifests, then waits for rollout
- the default build base image is `eceasy/cli-proxy-api:latest`, so CodeBuild can populate an empty environment without local ECR pushes

Before the first CodeBuild run, make sure its source points to `https://github.com/conao3/aws-cli-proxy-api.git`.

The host and image in the base manifests are placeholders. Do not apply the base directly. The deploy buildspec supplies the environment-specific values to `scripts/prepare_manifests.sh`. An existing non-empty config on the PVC is not overwritten by a rollout or by a Secrets Manager change. Update the persisted config deliberately when rotating keys or changing application settings.

## Local validation

With Python 3, Bash, Make, and `kubectl` installed:

```bash
make check
```

This runs the offline renderer and initialization tests and builds both the base and prepared manifests with `kubectl kustomize`. It does not need AWS credentials, Docker, or a Kubernetes cluster. To inspect manifests without applying them:

```bash
workdir=$(mktemp -d)
scripts/prepare_manifests.sh "$workdir/manifests" proxy.example.invalid registry.example.invalid/cli-proxy-api:test
kubectl kustomize "$workdir/manifests"
rm -rf -- "$workdir"
```
