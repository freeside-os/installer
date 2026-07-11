"""Unit tests for BootloaderService."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch, MagicMock

from freeside_installer.services.runner import CommandRunner
from freeside_installer.services.bootloader import BootloaderService


class TestBootloaderService:
    def setup_method(self):
        self.runner = CommandRunner(dry_run=True)
        self.boot = BootloaderService(self.runner)

    def test_install_systemd_boot(self):
        self.boot.install_systemd_boot(Path("/mnt/target"))
        assert any("bootctl" in cmd for cmd in self.runner.history)

    @patch("freeside_installer.services.bootloader.BootloaderService._get_luks_uuid", return_value="1234-5678")
    def test_deploy_kernel_initramfs(self, mock_uuid):
        self.boot.deploy_kernel_initramfs(Path("/mnt/target"), "/dev/sda2")
        
        # Verify kernel and initrd copy commands are in history
        history = self.runner.history
        assert any("cp" in cmd and "/mnt/target/usr/lib/freeside/linux/kernel/vmlinuz" in cmd for cmd in history)
        assert any("cp" in cmd and "/mnt/target/usr/lib/freeside/initramfs.cpio" in cmd for cmd in history)
        # Verify loader config directories and copies
        assert any("mkdir" in cmd and "/mnt/target/boot/loader" in cmd for cmd in history)
        assert any("mkdir" in cmd and "/mnt/target/boot/loader/entries" in cmd for cmd in history)

    def test_enroll_tpm2(self):
        self.boot.enroll_tpm2("/dev/sda2")
        assert any("systemd-cryptenroll" in cmd for cmd in self.runner.history)
