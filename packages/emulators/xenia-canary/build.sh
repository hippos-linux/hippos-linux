#!/usr/bin/env bash
set -euo pipefail

source "/work/build/common.sh"

NAME='xenia-canary'
REPO='https://github.com/xenia-canary/xenia-canary.git'
TAG="${XENIA_CANARY_TAG:-$(github_latest_tag "${REPO}")}"
WORK_ROOT="${WORK_ROOT:-/work/work/emulators}"
ARTIFACT_ROOT="${ARTIFACT_ROOT:-/artifacts}"
SRC="${WORK_ROOT}/${NAME}/source"
STAGING="${ARTIFACT_ROOT}/emulators/${NAME}"

log() { printf '[build:%s] %s\n' "${NAME}" "$*"; }

clone_source "${REPO}" "${TAG}" "${SRC}"
mapfile -t submodules < <(git -C "${SRC}" config --file .gitmodules --get-regexp '^submodule\..*\.path$' | awk '{print $2}' | grep -Ev '^third_party/(DirectX-Headers|DirectXShaderCompiler|xbyak_aarch64)$')
GIT_TERMINAL_PROMPT=0 git -C "${SRC}" submodule update --init --depth=1 --jobs 8 -- "${submodules[@]}"

cd "${SRC}"
export CC=clang-21 CXX=clang++-21
export AR=llvm-ar-21 RANLIB=llvm-ranlib-21 NM=llvm-nm-21
export LDFLAGS='-fuse-ld=lld-21'
export CMAKE_BUILD_PARALLEL_LEVEL=4
if ! spirv-opt --help | grep -q -- '--canonicalize-ids'; then
    sed -i 's/"--canonicalize-ids",//' tools/build/compile_shader_spirv.py
fi
log "Building native Linux release ${TAG}"
python3 xenia-build.py build --config=Release

binary="${SRC}/build/bin/Linux/Release/xenia_canary"
[[ -x "${binary}" ]] || die "native Xenia Canary binary was not produced"
rm -rf "${STAGING}/bin" "${STAGING}/emulator"
mkdir -p "${STAGING}/bin"
install -m 755 "${binary}" "${STAGING}/bin/xenia-canary.bin"
install -m 755 "/work/packages/emulators/${NAME}/launch-native.sh" "${STAGING}/bin/xenia-canary"
write_artifact_version "${STAGING}" "${TAG}"
log "Done. Artifact at ${STAGING}"
