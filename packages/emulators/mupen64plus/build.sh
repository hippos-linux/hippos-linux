#!/usr/bin/env bash
set -euo pipefail

source "/work/build/common.sh"

NAME='mupen64plus'
BASE_URL='https://github.com/mupen64plus'
GLIDEN64_URL='https://github.com/gonetz/GLideN64'

REPO_ROOT="${REPO_ROOT:-/work}"
ARTIFACT_ROOT="${ARTIFACT_ROOT:-/artifacts}"
WORK_ROOT="${WORK_ROOT:-/work/work/emulators}"
SRC="${WORK_ROOT}/${NAME}/source"
BUILD="${WORK_ROOT}/${NAME}/build"
DESTDIR="${WORK_ROOT}/${NAME}/install"
STAGING="${ARTIFACT_ROOT}/emulators/${NAME}"
PREFIX="${EMULATOR_RUNTIME_ROOT}/${NAME}"
PATCH_DIR="${REPO_ROOT}/packages/emulators/${NAME}"

log() { printf '[build:%s] %s\n' "${NAME}" "$*"; }

COMPONENTS=(
    mupen64plus-core
    mupen64plus-ui-console
    mupen64plus-audio-sdl
    mupen64plus-input-sdl
    mupen64plus-rsp-hle
    mupen64plus-video-glide64mk2
)

clone_component() {
    local url="$1" dest="$2"
    [[ -d "${dest}/.git" ]] && return 0
    log "Cloning ${url##*/}"
    GIT_TERMINAL_PROMPT=0 git -c credential.helper= clone --depth=1 "${url}" "${dest}"
}

apply_patch() {
    local src="$1" patch="$2"
    git -C "${src}" checkout -q -- .
    git -C "${src}" apply "${PATCH_DIR}/${patch}"
}

mkdir -p "${SRC}"
for comp in "${COMPONENTS[@]}"; do
    clone_component "${BASE_URL}/${comp}.git" "${SRC}/${comp}"
done

apply_patch "${SRC}/mupen64plus-core" 001-core-save-names-and-thumbnails.patch
apply_patch "${SRC}/mupen64plus-ui-console" 002-ui-open-64dd-disks.patch

_make_args=(
    INSTALL_STRIP_FLAG=
    NEW_DYNAREC=1
    DESTDIR="${DESTDIR}"
    PREFIX="${PREFIX}"
    SHAREDIR="${PREFIX}/share/mupen64plus"
    APIDIR="${SRC}/mupen64plus-core/src/api"
)
if [[ "${CROSS_BUILD}" -eq 1 ]]; then
    _make_args+=(
        CC="${GNU_ARCH}-gcc"
        CXX="${GNU_ARCH}-g++"
        LD="${GNU_ARCH}-ld"
        AR="${GNU_ARCH}-ar"
        HOST_CPU=aarch64
    )
fi

rm -rf "${BUILD}" "${DESTDIR}"

for comp in "${COMPONENTS[@]}"; do
    log "Building ${comp}"
    make -C "${SRC}/${comp}/projects/unix" clean "${_make_args[@]}" >/dev/null
    make -C "${SRC}/${comp}/projects/unix" -j"$(nproc)" all install "${_make_args[@]}"
done

if [[ "${GNU_ARCH}" == x86_64-linux-gnu ]]; then
    clone_component "${GLIDEN64_URL}.git" "${SRC}/GLideN64"
    COMPONENTS+=(GLideN64)
    log "Building GLideN64"
    cmake -S "${SRC}/GLideN64/src" -B "${BUILD}" \
        -DCMAKE_BUILD_TYPE=Release \
        -DMUPENPLUSAPI=ON \
        -DUSE_SYSTEM_LIBS=ON
    cmake --build "${BUILD}" -j"$(nproc)"
    install -Dm644 "${BUILD}/plugin/Release/mupen64plus-video-GLideN64.so" \
        "${DESTDIR}${PREFIX}/lib/mupen64plus/mupen64plus-video-gliden64.so"
    install -m644 "${SRC}/GLideN64/ini/"GLideN64*.ini "${DESTDIR}${PREFIX}/share/mupen64plus/"
fi

cp -a /usr/lib/"${GNU_ARCH}"/libminizip.so.1* "${DESTDIR}${PREFIX}/lib/"
patchelf --set-rpath '$ORIGIN' "${DESTDIR}${PREFIX}"/lib/libmupen64plus.so.2.0.0

rm -rf "${STAGING}"
mkdir -p "${STAGING}"
cp -a "${DESTDIR}${PREFIX}/." "${STAGING}/"

write_artifact_version "${STAGING}" "$(for comp in "${COMPONENTS[@]}"; do git -C "${SRC}/${comp}" rev-parse --short HEAD; done | cat - "${PATCH_DIR}"/build.sh "${PATCH_DIR}"/*.patch | sha256sum | cut -c1-12)"
log "Done. Artifact at ${STAGING}"
