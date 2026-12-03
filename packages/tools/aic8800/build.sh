#!/usr/bin/env bash
set -euo pipefail

source "/work/build/common.sh"

NAME='aic8800'
REPO='https://github.com/radxa-pkg/aic8800.git'
REF="${AIC8800_REF:-5562c254b0231be34588dc608ec28c4f1d613285}"
ARTIFACT_ROOT="${ARTIFACT_ROOT:-/artifacts}"
WORK_ROOT="${WORK_ROOT:-/work/work/tools}"
SRC="${WORK_ROOT}/${NAME}/source"
USB_DRIVERS="${SRC}/src/USB/driver_fw/drivers"
STAGING="${ARTIFACT_ROOT}/${BUILD_TARGET}/tools/${NAME}"

log() { printf '[build:%s] %s\n' "${NAME}" "$*"; }

if [[ ! -d "${SRC}/.git" ]] || ! git -C "${SRC}" cat-file -e "${REF}^{commit}" 2>/dev/null; then
    rm -rf "${SRC}"
    git clone --quiet "${REPO}" "${SRC}"
fi
git -C "${SRC}" checkout --quiet --force "${REF}"
git -C "${SRC}" clean --quiet -fdx

log "Applying packaging patches"
{ grep -rlIZ $'\r' "${SRC}"/src/*/driver_fw/driver* || true; } | xargs -0 -r sed -i 's/\r$//'
mapfile -t PACKAGING_PATCHES < <(package_list "${SRC}/debian/patches/series")
[[ "${#PACKAGING_PATCHES[@]}" -gt 0 ]] || { log "No packaging patches found in debian/patches/series"; exit 1; }
for patch_name in "${PACKAGING_PATCHES[@]}"; do
    patch -d "${SRC}" -p1 -s --fuzz=0 < "${SRC}/debian/patches/${patch_name}"
done
for patch_file in "$(dirname "${BASH_SOURCE[0]}")"/*.patch; do
    [[ -f "${patch_file}" ]] || continue
    patch -d "${SRC}" -p1 -s --fuzz=0 < "${patch_file}"
done

BUILT_ANY=0
for variant in $(kernel_variants); do
    KERNEL_SOURCE_DIR="$(extract_kernel_headers "${variant}" "${WORK_ROOT}/${NAME}/headers-${variant}")" || {
        log "No ${variant} kernel headers artifact — skipping ${variant}"
        continue
    }
    KVER="$(basename "${KERNEL_SOURCE_DIR}")"
    KVER="${KVER#linux-headers-}"
    log "Building AIC8800 USB drivers against kernel ${KVER} (${variant})"
    prepare_kernel_headers "${KERNEL_SOURCE_DIR}"
    for module_dir in "${USB_DRIVERS}/aic8800" "${USB_DRIVERS}/aic_btusb"; do
        kernel_module_make -C "${KERNEL_SOURCE_DIR}" M="${module_dir}" clean >/dev/null 2>&1 || true
        kernel_module_make -C "${KERNEL_SOURCE_DIR}" M="${module_dir}" modules
    done

    mkdir -p "${STAGING}/lib/modules/${KVER}/extra"
    cp "${USB_DRIVERS}/aic8800/aic_load_fw/aic_load_fw.ko" \
       "${USB_DRIVERS}/aic8800/aic8800_fdrv/aic8800_fdrv.ko" \
       "${USB_DRIVERS}/aic_btusb/aic_btusb.ko" \
       "${STAGING}/lib/modules/${KVER}/extra/"
    BUILT_ANY=1
done

[[ "${BUILT_ANY}" -eq 1 ]] || { log "Built for no kernel variant"; exit 1; }

log "Staging USB firmware"
rm -rf "${STAGING}/lib/firmware/aic8800_fw"
mkdir -p "${STAGING}/lib/firmware/aic8800_fw/USB"
cp -r "${SRC}/src/USB/driver_fw/fw/." "${STAGING}/lib/firmware/aic8800_fw/USB/"

log "Done. Artifact at ${STAGING}"
