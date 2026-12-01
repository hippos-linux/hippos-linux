#!/usr/bin/env bash
set -euo pipefail

binary="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/xenia-canary.bin"
args=()
storage_set=0
for arg in "$@"; do
    case "${arg}" in
        --storage_root=*) storage_set=1 ;;
        z:/*|Z:/*) arg="${arg:2}" ;;
    esac
    args+=("${arg}")
done
if [[ "${storage_set}" -eq 0 && -n "${XENIA_HOME:-}" ]]; then
    args+=("--storage_root=${XENIA_HOME}")
fi
exec "${binary}" --gpu=vulkan "${args[@]}"
