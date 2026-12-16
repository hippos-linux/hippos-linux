#!/usr/bin/env bash
set -euo pipefail

source "/work/build/common.sh"

NAME='riverhorse'
REPO='https://github.com/thenotoriousfox/riverhorse.git'
TAG="${RIVERHORSE_TAG:-$(github_latest_tag "${REPO}")}"

WORK_ROOT="${WORK_ROOT:-/work/work/emulators}"
SRC="${WORK_ROOT}/${NAME}/source"

log() { printf '[build:%s] %s\n' "${NAME}" "$*"; }

log "Building ${TAG}"
clone_source "${REPO}" "${TAG}" "${SRC}"

DEPS_SCRIPT="${SRC}/scripts/deps/build-dependencies-linux.sh"
dep_pin() {
    local pin
    pin="$(sed -n "s/^$1=//p" "${DEPS_SCRIPT}")"
    [[ -n "${pin}" ]] || die "$1 pin not found in ${DEPS_SCRIPT}"
    printf '%s' "${pin}"
}
CPUINFO="$(dep_pin CPUINFO)"
DISCORD_RPC="$(dep_pin DISCORD_RPC)"
SHADERC="$(dep_pin SHADERC)"
SOUNDTOUCH="$(dep_pin SOUNDTOUCH)"
SPIRV_CROSS="$(dep_pin SPIRV_CROSS)"

BUILT_BIN='riverhorse'
STAGED_BIN='riverhorse'
VERSION="${TAG}"
DOC_FILES=(LICENSE NOTICE.md)
source "/work/packages/emulators/duckstation/duckstation-family.sh"
