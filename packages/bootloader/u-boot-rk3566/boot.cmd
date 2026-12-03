# To use your device's own panel, copy the .dtb from its original card's boot partition into stock/ on this partition.
# To use a different panel, copy its overlay to overlays/mipi-panel.dtbo on this partition.
# To force a device tree, put its file name in fdtfile.txt as: fdtfile=rk3566-<board>.dtb
# devices/README.txt lists the handhelds that need it and the file to copy for each.

setenv bootpart "${devtype} ${devnum}:${distro_bootpart}"
setexpr fdtfile sub "^rockchip/" "" "${fdtfile}"

if test -e ${bootpart} fdtfile.txt; then
    load ${bootpart} ${pxefile_addr_r} fdtfile.txt
    env import -t ${pxefile_addr_r} ${filesize} fdtfile
fi

setenv bootdir current
if test -e ${bootpart} hippos-tryboot.json; then
    if test -e ${bootpart} tryboot.used; then
        echo "Previous try of the update did not finish booting; starting the current system"
    else
        mw.b ${pxefile_addr_r} 0x31 1
        fatwrite ${bootpart} ${pxefile_addr_r} tryboot.used 1
        setenv bootdir try
    fi
fi
echo "Booting ${bootdir}/ with ${fdtfile} (${board_name})"

load ${bootpart} ${pxefile_addr_r} ${bootdir}/boot.env
env import -t ${pxefile_addr_r} ${filesize} bootargs

load ${bootpart} ${kernel_addr_r} ${bootdir}/vmlinuz
load ${bootpart} ${ramdisk_addr_r} ${bootdir}/initrd.img
setenv ramdisk_size ${filesize}
load ${bootpart} ${fdt_addr_r} ${bootdir}/dtbs/${fdtfile}
fdt addr ${fdt_addr_r}
fdt resize 65536
if test -e ${bootpart} overlays/mipi-panel.dtbo; then
    load ${bootpart} ${fdtoverlay_addr_r} overlays/mipi-panel.dtbo
    if fdt apply ${fdtoverlay_addr_r}; then
        echo "Panel overlay applied"
    else
        echo "Panel overlay failed; booting ${fdtfile} without it"
        load ${bootpart} ${fdt_addr_r} ${bootdir}/dtbs/${fdtfile}
        fdt addr ${fdt_addr_r}
    fi
fi

booti ${kernel_addr_r} ${ramdisk_addr_r}:${ramdisk_size} ${fdt_addr_r}
