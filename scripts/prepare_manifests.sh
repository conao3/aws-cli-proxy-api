#!/usr/bin/env bash
set -euo pipefail

if (( $# != 3 )); then
  echo "usage: prepare_manifests.sh NEW_DIRECTORY INGRESS_HOST IMAGE" >&2
  exit 2
fi

destination=$1
host=$2
image=$3
label='[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?'
host_pattern="^${label}(\\.${label})+$"
if (( ${#host} > 253 )) || [[ ! $host =~ $host_pattern ]]; then
  echo "INGRESS_HOST must be a lowercase DNS hostname" >&2
  exit 2
fi
image_pattern='^[a-zA-Z0-9][a-zA-Z0-9._/:@-]*$'
if [[ ! $image =~ $image_pattern ]]; then
  echo "IMAGE contains unexpected characters" >&2
  exit 2
fi

source_dir=$(cd -- "$(dirname -- "$0")/../k8s/cli-proxy-api" && pwd)
if ! grep -Fqx -- '  - host: cli-proxy-api.example.invalid' "$source_dir/ingress.yaml" ||
   ! grep -Fqx -- '        image: registry.example.invalid/cli-proxy-api:placeholder' "$source_dir/deployment.yaml"; then
  echo "expected deployment placeholders were not found" >&2
  exit 1
fi

mkdir -- "$destination"
for source in "$source_dir"/*.yaml; do
  name=${source##*/}
  case "$name" in
    ingress.yaml)
      sed "s|^  - host: cli-proxy-api\.example\.invalid$|  - host: $host|" -- "$source" > "$destination/$name"
      ;;
    deployment.yaml)
      sed "s|^        image: registry\.example\.invalid/cli-proxy-api:placeholder$|        image: $image|" -- "$source" > "$destination/$name"
      ;;
    *)
      cp -- "$source" "$destination/$name"
      ;;
  esac
done
