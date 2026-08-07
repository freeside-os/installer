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

    @patch("pathlib.Path.glob", return_value=[Path("/mnt/target/usr/lib/kernel/uki-7.1.3.efi")])
    def test_deploy_uki(self, mock_glob):
        self.boot.deploy_uki(Path("/mnt/target"))
        
        # Verify UKI copy commands are in history
        history = self.runner.history
        assert any("cp" in cmd and "/mnt/target/usr/lib/kernel/uki-7.1.3.efi" in cmd and "/mnt/target/boot/EFI/Linux/freeside.efi" in cmd for cmd in history)
        assert any("cp" in cmd and "/mnt/target/usr/lib/kernel/uki-7.1.3.efi" in cmd and "/mnt/target/boot/EFI/BOOT/BOOTX64.EFI" in cmd for cmd in history)
        # Verify loader config directory
        assert any("mkdir" in cmd and "/mnt/target/boot/loader" in cmd for cmd in history)

    def test_enroll_tpm2(self):
        self.boot.enroll_tpm2("/dev/sda2")
        assert any("systemd-cryptenroll" in cmd for cmd in self.runner.history)
