"""Unit tests for StorageService and BtrfsService."""

from __future__ import annotations

from pathlib import Path

from freeside_installer.services.runner import CommandRunner
from freeside_installer.services.storage import StorageService
from freeside_installer.services.btrfs import BtrfsService


class TestStorageService:
    def setup_method(self):
        self.runner = CommandRunner(dry_run=True)
        self.storage = StorageService(self.runner)

    def test_format_esp_command(self):
        self.storage.format_esp("/dev/sda1")
        assert ["run0", "mkfs.vfat", "-F32", "/dev/sda1"] in self.runner.history

    def test_luks_format_command(self):
        self.storage.luks_format("/dev/sda2", "passphrase")
        cmd = self.runner.history[0]
        assert cmd[0] == "run0"
        assert "cryptsetup" in cmd
        assert "luksFormat" in cmd
        assert "--batch-mode" in cmd
        assert "/dev/sda2" in cmd

    def test_set_root_partition_type_sda(self):
        self.storage.set_root_partition_type("/dev/sda2")
        cmd = self.runner.history[0]
        assert cmd == ["run0", "sfdisk", "--part-type", "/dev/sda", "2", "4f68bce3-e8cd-4db1-96e7-fbcaf984b709"]

    def test_set_root_partition_type_nvme(self):
        self.storage.set_root_partition_type("/dev/nvme0n1p2")
        cmd = self.runner.history[0]
        assert cmd == ["run0", "sfdisk", "--part-type", "/dev/nvme0n1", "2", "4f68bce3-e8cd-4db1-96e7-fbcaf984b709"]

    def test_luks_open_tracks_mapper(self):
        self.storage.luks_open("/dev/sda2", "freeside_crypt", "pass")
        assert "freeside_crypt" in self.storage.active_mappers

    def test_luks_close_removes_mapper(self):
        self.storage.luks_open("/dev/sda2", "freeside_crypt", "pass")
        self.storage.luks_close("freeside_crypt")
        assert "freeside_crypt" not in self.storage.active_mappers

    def test_close_all_clears_mappers(self):
        self.storage.luks_open("/dev/sda2", "mapper1", "pass")
        self.storage.luks_open("/dev/sda3", "mapper2", "pass")
        self.storage.close_all()
        assert self.storage.active_mappers == []

    def test_close_all_reverse_order(self):
        self.storage.luks_open("/dev/sda2", "mapper1", "pass")
        self.storage.luks_open("/dev/sda3", "mapper2", "pass")
        self.storage.close_all()
        close_cmds = [h for h in self.runner.history if "close" in h]
        # mapper2 should be closed before mapper1 (reverse order)
        assert close_cmds[0][-1] == "mapper2"
        assert close_cmds[1][-1] == "mapper1"
    def test_mount_esp_tracks_mount(self):
        self.storage.mount_esp("/dev/sda1", Path("/mnt/target"))
        assert Path("/mnt/target/boot") in self.storage._active_mounts
        # Verify mount command
        mount_cmd = self.runner.history[1]
        assert "mount" in mount_cmd
        assert "/dev/sda1" in mount_cmd
        assert "/mnt/target/boot" in mount_cmd

    def test_close_all_unmounts_esp(self):
        self.storage.mount_esp("/dev/sda1", Path("/mnt/target"))
        self.storage.close_all()
        assert Path("/mnt/target/boot") not in self.storage._active_mounts
        # Verify umount was called
        umount_cmd = self.runner.history[2]
        assert "umount" in umount_cmd
        assert "/mnt/target/boot" in umount_cmd

    def test_unmount_all_clears_esp_mounts(self):
        self.storage.mount_esp("/dev/sda1", Path("/mnt/target"))
        self.storage.unmount_all()
        assert self.storage._active_mounts == []

    def test_close_mappers_clears_mappers(self):
        self.storage.luks_open("/dev/sda2", "mapper1", "pass")
        self.storage.close_mappers()
        assert self.storage.active_mappers == []


class TestBtrfsService:

    def setup_method(self):
        self.runner = CommandRunner(dry_run=True)
        self.btrfs = BtrfsService(self.runner)

    def test_format_pool_command(self):
        self.btrfs.format_pool("/dev/mapper/crypt")
        cmd = self.runner.history[0]
        assert "mkfs.btrfs" in cmd
        assert "-L" in cmd
        assert "freeside_system" in cmd
        assert "/dev/mapper/crypt" in cmd

    def test_create_subvolumes_basic(self):
        self.btrfs.create_subvolumes(Path("/mnt/pool"))
        cmds = self.runner.history
        subvols = [c[-1] for c in cmds if "subvolume" in c and "create" in c]
        assert any("@rootfs_gen0" in s for s in subvols)
        assert any("@var" in s for s in subvols)
        set_default_cmds = [c for c in cmds if "set-default" in c]
        assert len(set_default_cmds) == 1
        assert "@rootfs_gen0" in set_default_cmds[0][-1]

    def test_create_subvolumes_with_home(self):
        self.btrfs.create_subvolumes(Path("/mnt/pool"), create_home=True)
        subvols = [c[-1] for c in self.runner.history if "subvolume" in c]
        assert any("@home" in s for s in subvols)

    def test_seal_rootfs(self):
        self.btrfs.seal_rootfs(Path("/mnt/target"))
        assert self.runner.history == [
            ["run0", "btrfs", "filesystem", "sync", "/mnt/target"],
            ["run0", "btrfs", "property", "set", "/mnt/target", "ro", "true"],
        ]

    def test_create_subvolumes_no_home_by_default(self):
        self.btrfs.create_subvolumes(Path("/mnt/pool"), create_home=False)
        subvols = [c[-1] for c in self.runner.history if "subvolume" in c]
        assert not any("@home" in s for s in subvols)

    def test_mount_pool_tracks_mount(self):
        self.btrfs.mount_pool("/dev/mapper/crypt", Path("/mnt/pool"))
        assert Path("/mnt/pool") in self.btrfs.active_mounts

    def test_mount_target_layout_tracks_mounts(self):
        self.btrfs.mount_target_layout("/dev/mapper/crypt", Path("/mnt/target"), create_home=True)
        mounts = self.btrfs.active_mounts
        assert Path("/mnt/target") in mounts
        assert Path("/mnt/target/var") in mounts
        assert Path("/mnt/target/home") in mounts

    def test_unmount_all_clears_list(self):
        self.btrfs.mount_pool("/dev/mapper/crypt", Path("/mnt/pool"))
        self.btrfs.unmount_all()
        assert self.btrfs.active_mounts == []

    def test_mount_etc_overlay_creates_dirs_mounts_and_tracks(self):
        target = Path("/mnt/target")
        self.btrfs.mount_etc_overlay(target)

        assert [
            "run0",
            "mkdir",
            "-p",
            "/mnt/target/usr/share/freeside/etc",
            "/mnt/target/var/lib/freeside/mutable-etc",
            "/mnt/target/var/lib/freeside/etc-work",
            "/mnt/target/etc",
        ] in self.runner.history
        assert [
            "run0",
            "chmod",
            "0755",
            "/mnt/target/var/lib/freeside",
            "/mnt/target/var/lib/freeside/mutable-etc",
            "/mnt/target/etc",
        ] in self.runner.history
        assert [
            "run0",
            "chmod",
            "0700",
            "/mnt/target/var/lib/freeside/etc-work",
        ] in self.runner.history
        assert [
            "run0",
            "mount",
            "-t",
            "overlay",
            "overlay",
            "-o",
            "lowerdir=/mnt/target/usr/share/freeside/etc,upperdir=/mnt/target/var/lib/freeside/mutable-etc,workdir=/mnt/target/var/lib/freeside/etc-work,redirect_dir=on,index=off,xino=on",
            "/mnt/target/etc",
        ] in self.runner.history
        assert Path("/mnt/target/etc") in self.btrfs.active_mounts

    def test_unmount_all_unmounts_etc_overlay_before_var_and_root(self):
        target = Path("/mnt/target")
        self.btrfs.mount_target_layout("/dev/mapper/crypt", target, create_home=True)
        self.btrfs.mount_etc_overlay(target)
        self.btrfs.unmount_all()

        umount_targets = [cmd[-1] for cmd in self.runner.history if "umount" in cmd]
        assert umount_targets == [
            "/mnt/target/etc",
            "/mnt/target/home",
            "/mnt/target/var",
            "/mnt/target",
        ]

