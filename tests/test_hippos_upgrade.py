"""Unit tests for overlays/rootfs/usr/lib/hippos/hippos-upgrade.

The script has no .py extension (it's installed straight into the image as
a CLI tool), so it's loaded here via SourceFileLoader rather than a normal
import. Only pure functions are exercised — nothing here touches btrfs,
GRUB, the network, or root-owned paths, so it's safe to run on any dev
machine.
"""

import importlib.machinery
import importlib.util
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / "overlays" / "rootfs" / "usr" / "lib" / "hippos"
sys.path.insert(0, str(LIB))
SCRIPT_PATH = LIB / "hippos-upgrade"


def _load_hippos_upgrade():
    loader = importlib.machinery.SourceFileLoader("hippos_upgrade", str(SCRIPT_PATH))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


hu = _load_hippos_upgrade()


class VerTupleTests(unittest.TestCase):
    def test_equal_length_versions_compare_normally(self):
        self.assertLess(hu.ver_tuple("0.5.1"), hu.ver_tuple("0.5.10"))
        self.assertGreater(hu.ver_tuple("0.5.2"), hu.ver_tuple("0.5.1"))

    def test_short_and_long_forms_of_same_version_are_equal(self):
        # Regression test: ver_tuple used to right-pad *after* truncating,
        # so "1.2" (5-tuple) and "1.2.0" (6-tuple) compared unequal even
        # though they name the same version.
        self.assertEqual(hu.ver_tuple("1.2"), hu.ver_tuple("1.2.0"))
        self.assertEqual(hu.ver_tuple("1"), hu.ver_tuple("1.0.0"))
        self.assertFalse(hu.ver_tuple("1.2") < hu.ver_tuple("1.2.0"))
        self.assertFalse(hu.ver_tuple("1.2.0") < hu.ver_tuple("1.2"))

    def test_v_prefix_is_stripped(self):
        self.assertEqual(hu.ver_tuple("v0.5.1"), hu.ver_tuple("0.5.1"))

    def test_extra_components_beyond_patch_are_ignored(self):
        self.assertEqual(hu.ver_tuple("1.2.3.4"), hu.ver_tuple("1.2.3"))


def _subvol_list_output(names) -> str:
    """Build fake `btrfs subvolume list -o` output for the given subvol names."""
    return "\n".join(
        f"ID {260 + i} gen {900 + i} top level 5 path {name}"
        for i, name in enumerate(names)
    )


class SortDeploymentNamesTests(unittest.TestCase):
    def test_sorts_numerically_not_lexicographically(self):
        names = ["@rootfs-0.5.10", "@rootfs-0.5.2", "@rootfs-0.5.1"]
        self.assertEqual(
            hu.sort_deployment_names(names),
            ["@rootfs-0.5.1", "@rootfs-0.5.2", "@rootfs-0.5.10"],
        )

    def test_kernel_snapshots_sort_after_os_deployments(self):
        # Kernel snapshot names carry a kernel version that ver_tuple can't
        # parse; they must sort last so they become the boot-counter fallback.
        names = ["@rootfs-kernel-6.12.1-hippos", "@rootfs", "@rootfs-0.6.3", "@rootfs-0.6.2"]
        self.assertEqual(
            hu.sort_deployment_names(names),
            ["@rootfs-0.6.2", "@rootfs-0.6.3", "@rootfs", "@rootfs-kernel-6.12.1-hippos"],
        )


class ParseDeploymentNamesTests(unittest.TestCase):
    def test_filters_to_rootfs_names_and_sorts_numerically(self):
        output = _subvol_list_output(
            ["@userdata", "@rootfs", "@rootfs-0.5.10", "@rootfs-0.5.2", "@overlay", "@rootfs.new"])
        self.assertEqual(
            hu.parse_deployment_names(output),
            ["@rootfs-0.5.2", "@rootfs-0.5.10", "@rootfs"],
        )

    def test_empty_output_yields_empty_list(self):
        self.assertEqual(hu.parse_deployment_names(""), [])


class ParseCurrentSubvolTests(unittest.TestCase):
    def test_extracts_subvol_from_overlay_lowerdir(self):
        mounts = (
            "sysfs /sys sysfs rw 0 0\n"
            "/dev/sda2 /run/hippos-btrfs btrfs rw,subvolid=5 0 0\n"
            "overlay / overlay rw,lowerdir=/run/hippos-btrfs/@rootfs-0.5.1,"
            "upperdir=/run/hippos-btrfs/@overlay/upper,"
            "workdir=/run/hippos-btrfs/@overlay/work 0 0\n"
            "/dev/sda3 /userdata btrfs rw,subvol=/@userdata 0 0\n"
        )
        self.assertEqual(hu.parse_current_subvol(mounts), "@rootfs-0.5.1")

    def test_falls_back_to_bare_rootfs_when_no_overlay_root(self):
        mounts = "/dev/sda2 / btrfs rw,subvol=/@rootfs 0 0\n"
        self.assertEqual(hu.parse_current_subvol(mounts), "@rootfs")


class PlanApplyTests(unittest.TestCase):
    """These assert the actual prune/rename *decisions* — the externally
    meaningful behaviour of cmd_apply — not that some mock got called."""

    def test_running_rootfs_is_renamed_to_its_version(self):
        plan = hu.plan_apply(
            running="@rootfs", cur_version="0.6.8",
            existing_deployments=["@rootfs"],
        )
        self.assertEqual(plan.retire_running_as, "@rootfs-0.6.8")
        self.assertEqual(plan.prune, [])
        self.assertEqual(plan.final_deployments, ["@rootfs-0.6.8", "@rootfs"])

    def test_steady_state_prunes_the_previous_rollback(self):
        plan = hu.plan_apply(
            running="@rootfs", cur_version="0.6.9",
            existing_deployments=["@rootfs-0.6.8", "@rootfs"],
        )
        self.assertEqual(plan.prune, ["@rootfs-0.6.8"])
        self.assertEqual(plan.retire_running_as, "@rootfs-0.6.9")
        self.assertEqual(plan.final_deployments, ["@rootfs-0.6.9", "@rootfs"])

    def test_versioned_deployment_from_the_old_scheme_keeps_its_name(self):
        # Systems updated before @rootfs was always the newest run from
        # @rootfs-<version>, with the install-time @rootfs left behind.
        plan = hu.plan_apply(
            running="@rootfs-0.6.7", cur_version="0.6.7",
            existing_deployments=["@rootfs-0.6.6", "@rootfs-0.6.7", "@rootfs"],
        )
        self.assertIsNone(plan.retire_running_as)
        self.assertEqual(plan.prune, ["@rootfs-0.6.6", "@rootfs"])
        self.assertEqual(plan.final_deployments, ["@rootfs-0.6.7", "@rootfs"])

    def test_update_while_rolled_back_replaces_the_newer_rootfs(self):
        plan = hu.plan_apply(
            running="@rootfs-0.6.8", cur_version="0.6.8",
            existing_deployments=["@rootfs-0.6.8", "@rootfs"],
        )
        self.assertEqual(plan.prune, ["@rootfs"])
        self.assertIsNone(plan.retire_running_as)

    def test_prune_order_uses_numeric_not_lexicographic_order(self):
        plan = hu.plan_apply(
            running="@rootfs-0.5.10", cur_version="0.5.10",
            existing_deployments=["@rootfs-0.5.2", "@rootfs-0.5.9", "@rootfs-0.5.10"],
        )
        self.assertEqual(plan.prune, ["@rootfs-0.5.2", "@rootfs-0.5.9"])

    def test_os_update_prunes_kernel_snapshots(self):
        plan = hu.plan_apply(
            running="@rootfs", cur_version="0.6.2",
            existing_deployments=["@rootfs", "@rootfs-kernel-6.12.1-hippos"],
        )
        self.assertEqual(plan.prune, ["@rootfs-kernel-6.12.1-hippos"])
        self.assertEqual(plan.final_deployments, ["@rootfs-0.6.2", "@rootfs"])


class UpdateSpaceShortfallTests(unittest.TestCase):
    GB = 1024 ** 3
    PAYLOAD = {"size": 2 * GB, "installed_size": 6 * GB}

    def test_fits_with_room_for_archive_extraction_and_reserve(self):
        free = 8 * self.GB + hu.UPDATE_SPACE_RESERVE
        self.assertEqual(hu.update_space_shortfall(free, self.PAYLOAD, True, 1.0), 0)

    def test_reports_missing_bytes_when_archive_must_still_be_downloaded(self):
        free = 7 * self.GB
        self.assertEqual(
            hu.update_space_shortfall(free, self.PAYLOAD, True, 1.0),
            1 * self.GB + hu.UPDATE_SPACE_RESERVE,
        )

    def test_cached_or_elsewhere_archive_needs_no_space(self):
        free = 6 * self.GB + hu.UPDATE_SPACE_RESERVE
        self.assertEqual(hu.update_space_shortfall(free, self.PAYLOAD, False, 1.0), 0)

    def test_extracted_size_is_scaled_by_compression(self):
        free = 3 * self.GB + hu.UPDATE_SPACE_RESERVE
        self.assertEqual(hu.update_space_shortfall(free, self.PAYLOAD, False, 0.5), 0)
        self.assertEqual(hu.update_space_shortfall(free - 1, self.PAYLOAD, False, 0.5), 1)

    def test_manifest_without_sizes_skips_the_check(self):
        self.assertEqual(hu.update_space_shortfall(0, {"url": "x"}, True, 1.0), 0)


class BtrfsDeviceTests(unittest.TestCase):
    def mounts(self, text):
        return mock.patch("builtins.open", mock.mock_open(read_data=text))

    def test_prefers_the_system_volume_the_initramfs_mounted(self):
        text = ("/dev/mmcblk1p3 /userdata btrfs rw 0 0\n"
                "/dev/mmcblk0p2 /run/hippos-btrfs btrfs rw 0 0\n")
        with self.mounts(text):
            self.assertEqual(hu.btrfs_device(), "/dev/mmcblk0p2")

    def test_build_chroot_without_initramfs_mounts_uses_first_btrfs(self):
        with self.mounts("tmpfs /tmp tmpfs rw 0 0\n/dev/loop0p3 /mnt/root btrfs rw 0 0\n"):
            self.assertEqual(hu.btrfs_device(), "/dev/loop0p3")


class CompressionRatioTests(unittest.TestCase):
    COMPSIZE = ("Processed 120000 files, 90000 regular extents (90000 refs), 30000 inline.\n"
                "Type       Perc     Disk Usage   Uncompressed Referenced\n"
                "TOTAL       57%     2759000000   4831000000   4831000000\n"
                "none       100%     1000000000   1000000000   1000000000\n")

    def test_ratio_is_disk_usage_over_uncompressed(self):
        self.assertAlmostEqual(hu.parse_compression_ratio(self.COMPSIZE), 2759 / 4831)

    def test_unreadable_output_assumes_no_compression(self):
        self.assertEqual(hu.parse_compression_ratio(""), 1.0)

    def test_missing_compsize_assumes_no_compression(self):
        with mock.patch.object(hu.subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(hu.deployment_compression_ratio("/x"), 1.0)


class UnallocatedRoomTests(unittest.TestCase):
    GB = 1024 ** 3
    USAGE = "Overall:\n    Device size:\t\t 512110190592\n    Device unallocated:\t\t 4294967296\n"

    def test_parses_unallocated_bytes_from_btrfs_usage(self):
        self.assertEqual(hu.parse_unallocated_bytes(self.USAGE), 4 * self.GB)

    def test_enough_unallocated_space_skips_balance(self):
        with mock.patch.object(hu, "unallocated_bytes", return_value=4 * self.GB), \
             mock.patch.object(hu.subprocess, "run") as run:
            self.assertTrue(hu.make_unallocated_room(1 * self.GB))
        run.assert_not_called()

    def test_balances_until_enough_space_is_unallocated(self):
        free = iter([0, 0, 2 * self.GB])
        with mock.patch.object(hu, "unallocated_bytes", side_effect=lambda: next(free)), \
             mock.patch.object(hu.subprocess, "run") as run, mock.patch.object(hu, "log"):
            self.assertTrue(hu.make_unallocated_room(1 * self.GB))
        self.assertEqual([c.args[0][3] for c in run.call_args_list], ["-dusage=0", "-dusage=10"])

    def test_system_only_volume_can_be_compacted_completely(self):
        free = iter([0, 0, 0, 0, 0, 2 * self.GB])
        with mock.patch.object(hu, "unallocated_bytes", side_effect=lambda: next(free)), \
             mock.patch.object(hu.subprocess, "run") as run, mock.patch.object(hu, "log"):
            self.assertTrue(hu.make_unallocated_room(1 * self.GB, hu.SYSTEM_VOLUME_BALANCE_STEPS))
        self.assertEqual([c.args[0][3] for c in run.call_args_list],
                         ["-dusage=0", "-dusage=10", "-dusage=25", "-dusage=50", "-dusage=75"])

    def test_reports_failure_when_balancing_frees_too_little(self):
        with mock.patch.object(hu, "unallocated_bytes", return_value=0), \
             mock.patch.object(hu.subprocess, "run"), mock.patch.object(hu, "log"):
            self.assertFalse(hu.make_unallocated_room(1 * self.GB))

    def test_room_covers_new_data_chunks_and_their_metadata(self):
        self.assertEqual(hu.unallocated_room_needed({"installed_size": 16 * self.GB}, 1.0), 17 * self.GB)

    def test_manifest_without_installed_size_needs_no_room(self):
        self.assertEqual(hu.unallocated_room_needed({"url": "x"}, 1.0), 0)




class FirmwareBootTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        self.efi = self.tmp / "efi"
        self.efi.mkdir()
        (self.efi / "config.txt").write_text("arm_64bit=1\nos_prefix=current/\nmax_framebuffers=2\n")
        self.btrfs = self.tmp / "btrfs"
        self._deployment("@rootfs", {"6.18.40-hippos": "new"})
        self._deployment("@rootfs-0.6.10", {"6.18.30-hippos": "old"})

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp)

    def _deployment(self, name, kernels):
        root = self.btrfs / name
        (root / "boot").mkdir(parents=True)
        for release, tag in kernels.items():
            (root / "boot" / f"vmlinuz-{release}").write_text(f"{tag}-kernel")
            (root / "boot" / f"initrd.img-{release}").write_text(f"{tag}-initrd")
            lib = root / "usr" / "lib" / f"linux-image-{release}"
            (lib / "broadcom").mkdir(parents=True)
            (lib / "broadcom" / "bcm2712-rpi-5-b.dtb").write_text(f"{tag}-c1")
            (lib / "broadcom" / "bcm2712d0-rpi-5-b.dtb").write_text(f"{tag}-d0")
            (lib / "overlays").mkdir()
            (lib / "overlays" / "vc4-kms-v3d-pi5.dtbo").write_text(f"{tag}-overlay")
        firmware = root / "usr" / "lib" / "raspi-firmware"
        firmware.mkdir(parents=True)
        (firmware / "start4.elf").write_text(f"{name}-start4")
        (firmware / "fixup4.dat").write_text(f"{name}-fixup4")
        (firmware / "start.elf").write_text("pi3-only")

    def _patch(self, extra_args=()):
        from unittest import mock
        efi = self.efi
        return mock.patch.multiple(
            hu,
            EFI_MOUNT=str(efi),
            RPI_CONFIG_TXT=str(efi / "config.txt"),
            FIRMWARE_CURRENT_DIR=str(efi / "current"),
            FIRMWARE_TRYBOOT_DIR=str(efi / "try"),
            FIRMWARE_TRYBOOT_STATE=str(efi / "hippos-tryboot.json"),
            RPI_TRYBOOT_TXT=str(efi / "tryboot.txt"),
            UBOOT_SCRIPTS=(str(efi / "boot.ini"), str(efi / "boot.scr")),
            UBOOT_TRYBOOT_USED=str(efi / "tryboot.used"),
            SYSTEMD_REBOOT_PARAM=str(self.tmp / "reboot-param"),
            BTRFS_MNT=str(self.btrfs),
            efi_partition_mounted=lambda: True,
            default_kernel_variant=lambda: "standard",
            read_grub_cmdline_args=lambda: list(extra_args),
            log=lambda msg: None,
        )

    def _read(self, path):
        return (self.efi / path).read_text()

    def test_boot_set_has_kernel_initrd_device_trees_and_cmdline(self):
        with self._patch(extra_args=["usbhid.mousepoll=1"]):
            self.assertTrue(hu.firmware_loads_kernel())
            hu.write_firmware_boot("@rootfs", "abcd-02")
        self.assertEqual(self._read("current/kernel8.img"), "new-kernel")
        self.assertEqual(self._read("current/initramfs8"), "new-initrd")
        self.assertEqual(self._read("current/bcm2712d0-rpi-5-b.dtb"), "new-d0")
        self.assertEqual(self._read("current/overlays/vc4-kms-v3d-pi5.dtbo"), "new-overlay")
        self.assertTrue((self.efi / "current/overlays/README").exists())
        self.assertEqual(
            self._read("current/cmdline.txt"),
            "root=PARTUUID=abcd-02 rootfstype=btrfs rootflags=subvol=@rootfs ro quiet splash usbhid.mousepoll=1\n",
        )

    def _stage_update(self):
        with self._patch():
            hu.update_boot_menu("@rootfs", ["@rootfs", "@rootfs-0.6.10"], "uuid", "abcd-02",
                                fallback_subvol="@rootfs-0.6.10")

    def test_update_tries_new_deployment_once_and_keeps_old_as_default(self):
        self._stage_update()
        self.assertEqual(self._read("current/kernel8.img"), "old-kernel")
        self.assertEqual(self._read("current/bcm2712d0-rpi-5-b.dtb"), "old-d0")
        self.assertIn("subvol=@rootfs-0.6.10 ", self._read("current/cmdline.txt"))
        self.assertEqual(self._read("try/kernel8.img"), "new-kernel")
        self.assertEqual(self._read("try/bcm2712d0-rpi-5-b.dtb"), "new-d0")
        self.assertIn("subvol=@rootfs ", self._read("try/cmdline.txt"))
        self.assertEqual((self.tmp / "reboot-param").read_text(), "0 tryboot\n")
        self.assertEqual(self._read("tryboot.txt"), "arm_64bit=1\nos_prefix=try/\nmax_framebuffers=2\n")
        self.assertEqual(self._read("config.txt"), "arm_64bit=1\nos_prefix=current/\nmax_framebuffers=2\n")

    def test_u_boot_cards_with_either_boot_script_load_the_kernel(self):
        (self.efi / "config.txt").unlink()
        for script in ("boot.ini", "boot.scr"):
            (self.efi / script).write_text("odroidgoa-uboot-config\n")
            with self._patch():
                self.assertEqual(hu.boot_firmware(), "u-boot")
            (self.efi / script).unlink()
        with self._patch():
            self.assertIsNone(hu.boot_firmware())

    def test_update_refused_on_boot_partition_without_boot_sets(self):
        (self.efi / "config.txt").write_text("arm_64bit=1\nkernel=kernel8.img\n")
        with self.assertRaises(SystemExit):
            self._stage_update()
        self.assertFalse((self.efi / "try").exists())
        self.assertFalse((self.tmp / "reboot-param").exists())

    def test_successful_tryboot_becomes_default(self):
        self._stage_update()
        with self._patch():
            hu.confirm_firmware_tryboot("@rootfs", "6.18.40-hippos")
        self.assertEqual(self._read("current/kernel8.img"), "new-kernel")
        self.assertEqual(self._read("current/overlays/vc4-kms-v3d-pi5.dtbo"), "new-overlay")
        self.assertEqual(sorted(p.name for p in self.efi.iterdir() if p.is_dir() or p.suffix == ".txt"), ["config.txt", "current"])

    def test_boot_into_old_system_discards_tryboot(self):
        self._stage_update()
        with self._patch():
            hu.confirm_firmware_tryboot("@rootfs-0.6.10", "6.18.30-hippos")
        self.assertEqual(self._read("current/kernel8.img"), "old-kernel")
        self.assertEqual(sorted(p.name for p in self.efi.iterdir() if p.is_dir() or p.suffix == ".txt"), ["config.txt", "current"])

    def test_restart_of_es_before_the_reboot_keeps_the_staged_update(self):
        self._stage_update()
        pending = self.tmp / "update-pending"
        pending.touch()
        with self._patch(), mock.patch.multiple(
            hu, UPDATE_PENDING=str(pending), EFI_GRUBENV=str(self.efi / "grubenv"),
            current_subvol=lambda: "@rootfs",
        ), mock.patch.object(hu.os, "uname", return_value=mock.Mock(release="6.18.40-hippos")):
            hu.cmd_boot_success()
        self.assertEqual(self._read("current/kernel8.img"), "old-kernel")
        self.assertEqual(self._read("try/kernel8.img"), "new-kernel")
        self.assertTrue((self.efi / "tryboot.txt").exists())

    def test_pi4_firmware_follows_the_default_boot_set(self):
        self._stage_update()
        self.assertEqual(self._read("start4.elf"), "@rootfs-0.6.10-start4")
        self.assertEqual(self._read("fixup4.dat"), "@rootfs-0.6.10-fixup4")
        self.assertFalse((self.efi / "start.elf").exists())
        self.assertFalse((self.efi / "try" / "start4.elf").exists())


class GrubFallbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cfg = self.tmp / "grub.cfg"

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp)

    def _write(self, deployments):
        for subvol, release in deployments.items():
            boot = self.tmp / subvol / "boot"
            boot.mkdir(parents=True)
            (boot / f"vmlinuz-{release}").touch()
            (boot / f"initrd.img-{release}").touch()
        with mock.patch.multiple(
            hu, BTRFS_MNT=str(self.tmp), EFI_GRUB_CFG=str(self.cfg), EFI_GRUB_THEME=str(self.tmp / "theme"),
            require_efi_partition=lambda: None, default_kernel_variant=lambda: "standard",
            os_prober_entries=lambda: [], read_grub_cmdline_args=lambda: [],
        ):
            hu.write_grub_cfg("@rootfs", list(deployments), "uuid", "abcd-01")
        return self.cfg.read_text()

    def test_failed_boots_fall_back_to_the_entry_inside_advanced_options(self):
        cfg = self._write({"@rootfs-0.6.14": "6.18.30-hippos", "@rootfs": "6.18.40-hippos"})
        self.assertIn('set default="hippos_advanced>hippos_fallback"', cfg)
        submenu = cfg.index('submenu "Advanced options" --id=hippos_advanced {')
        self.assertGreater(cfg.index("--id=hippos_fallback"), submenu)

    def test_only_entry_is_its_own_fallback(self):
        cfg = self._write({"@rootfs": "6.18.40-hippos"})
        self.assertIn('set default="hippos_fallback"', cfg)
        self.assertLess(cfg.index("--id=hippos_fallback"), cfg.index('submenu "Advanced options"'))


class PruneOverlayBackupsTests(unittest.TestCase):
    def test_only_the_running_deployments_backup_is_kept(self):
        with tempfile.TemporaryDirectory() as backups:
            for name in ("overlay-old1", "overlay-current", "overlay-old2", "saves"):
                (Path(backups) / name / "usr").mkdir(parents=True)
            with mock.patch.object(hu, "OVERLAY_BACKUPS", backups), mock.patch.object(hu, "log"):
                hu.prune_overlay_backups("current")
            self.assertEqual(sorted(p.name for p in Path(backups).iterdir()), ["overlay-current", "saves"])

class UpdateAllEmulatorsTests(unittest.TestCase):
    def setUp(self):
        self.manifest = manifest = {"payloads": {"emulators": {
            "alpha": {"version": "2"}, "beta": {"version": "2"}, "gamma": {"version": "2"},
        }}}
        for name, value in {
            "fetch_manifest": mock.Mock(return_value=manifest),
            "get_channel": mock.Mock(return_value="stable"),
            "current_version": mock.Mock(return_value="0.6.16"),
            "emulator_up_to_date": mock.Mock(return_value=False),
            "installed_emulator_version": mock.Mock(return_value="1"),
            "log": mock.Mock(),
            "prune_removed_emulators": mock.Mock(),
            "sync_emulator_integration": mock.Mock(),
        }.items():
            patcher = mock.patch.object(hu, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_failed_emulator_does_not_stop_the_rest_and_is_reported(self):
        def install(name, info):
            if name == "beta":
                raise hu.DownloadError("SHA256 mismatch")
        with mock.patch.object(hu, "install_emulator", side_effect=install) as installer, \
                mock.patch.object(hu, "die", side_effect=SystemExit(1)) as die:
            with self.assertRaises(SystemExit):
                hu.cmd_update_all_emulators()
        self.assertEqual([c.args[0] for c in installer.call_args_list], ["alpha", "beta", "gamma"])
        die.assert_called_once_with("Could not update beta (2 of 3 updated)")

    def test_all_succeeding_does_not_fail(self):
        with mock.patch.object(hu, "install_emulator") as installer, \
                mock.patch.object(hu, "die") as die:
            hu.cmd_update_all_emulators()
        self.assertEqual(installer.call_count, 3)
        die.assert_not_called()
        hu.sync_emulator_integration.assert_called_once_with()

    def test_failed_updates_still_regenerate_the_integration(self):
        with mock.patch.object(hu, "install_emulator", side_effect=hu.DownloadError("SHA256 mismatch")), \
                mock.patch.object(hu, "die", side_effect=SystemExit(1)):
            with self.assertRaises(SystemExit):
                hu.cmd_update_all_emulators()
        hu.sync_emulator_integration.assert_called_once_with()

    def test_os_update_installs_emulators_without_failing_on_one(self):
        with mock.patch.object(hu, "install_emulator", side_effect=hu.DownloadError("SHA256 mismatch")), \
                mock.patch.object(hu, "die") as die:
            pending, failed = hu.update_emulators(self.manifest)
        self.assertEqual(pending, ["alpha", "beta", "gamma"])
        self.assertEqual(failed, ["alpha", "beta", "gamma"])
        die.assert_not_called()

class PruneRemovedEmulatorsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name, installed_by_hippos in {"kept": True, "held-back": True, "dropped": True,
                                          "user-copied": False, "kept.new": False}.items():
            (self.root / name).mkdir()
            if installed_by_hippos:
                (self.root / name / hu.INSTALLED_SHA256_FILE).write_text("abc\n")
        for name, value in {"EMULATORS_DIR": str(self.root), "log": mock.Mock()}.items():
            patcher = mock.patch.object(hu, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def remaining(self):
        return sorted(p.name for p in self.root.iterdir())

    def test_removes_dropped_and_unfinished_installs_only(self):
        hu.prune_removed_emulators({"payloads": {
            "emulators": {"kept": {}},
            "emulator_builds": {"held-back": [{"min_os": "9.9.9"}]},
        }})
        self.assertEqual(self.remaining(), ["held-back", "kept", "user-copied"])

    def test_manifest_without_emulators_removes_nothing(self):
        hu.prune_removed_emulators({"payloads": {}})
        self.assertEqual(self.remaining(), ["dropped", "held-back", "kept", "kept.new", "user-copied"])

    def test_runtime_data_left_in_an_unfinished_swap_goes_back_to_the_emulator(self):
        (self.root / "kept.new" / "current").mkdir()
        (self.root / "kept.new" / "current" / "title-update.bin").write_text("user data")
        hu.prune_removed_emulators({"payloads": {"emulators": {"kept": {}, "held-back": {}}}})
        self.assertEqual((self.root / "kept" / "current" / "title-update.bin").read_text(), "user data")
        self.assertNotIn("kept.new", self.remaining())

    def test_runtime_data_is_kept_when_the_emulator_already_made_a_new_one(self):
        (self.root / "kept.new" / "current").mkdir()
        (self.root / "kept.new" / "current" / "title-update.bin").write_text("user data")
        (self.root / "kept" / "current").mkdir()
        hu.prune_removed_emulators({"payloads": {"emulators": {"kept": {}, "held-back": {}}}})
        recovered = list((self.root / "kept" / "current").glob("recovered-*/title-update.bin"))
        self.assertEqual([p.read_text() for p in recovered], ["user data"])


class EmulatorBuildLabelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        package = self.root / "cgenius"
        package.mkdir()
        (package / "version").write_text("v3.6.4\n")
        (package / hu.INSTALLED_SHA256_FILE).write_text("old\n")
        for name, value in {"EMULATORS_DIR": str(self.root), "current_version": lambda: "0.7.3"}.items():
            patcher = mock.patch.object(hu, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def emulator_update(self, entry):
        manifest = {"version": "0.7.3", "payloads": {"emulators": {"cgenius": entry}}}
        return [u for u in hu.available_updates(manifest) if u.kind == "emulator"]

    def test_a_rebuild_of_the_same_version_shows_its_build(self):
        [update] = self.emulator_update({"version": "v3.6.4", "sha256": "new", "build": 2})
        self.assertEqual((update.installed, update.available), ("v3.6.4", "v3.6.4 build 2"))

    def test_the_installed_build_is_shown_once_recorded(self):
        (self.root / "cgenius" / hu.INSTALLED_BUILD_FILE).write_text("2\n")
        [update] = self.emulator_update({"version": "v3.6.4", "sha256": "new", "build": 3})
        self.assertEqual((update.installed, update.available), ("v3.6.4 build 2", "v3.6.4 build 3"))

    def test_a_first_build_shows_the_plain_version(self):
        [update] = self.emulator_update({"version": "v3.7.0", "sha256": "new", "build": 1})
        self.assertEqual((update.installed, update.available), ("v3.6.4", "v3.7.0"))

    def test_the_same_tarball_is_not_offered(self):
        self.assertEqual(self.emulator_update({"version": "v3.6.4", "sha256": "old", "build": 2}), [])

    def test_a_manifest_without_builds_still_works(self):
        [update] = self.emulator_update({"version": "v3.6.4", "sha256": "new"})
        self.assertEqual((update.installed, update.available), ("v3.6.4", "v3.6.4"))


if __name__ == "__main__":
    unittest.main()
