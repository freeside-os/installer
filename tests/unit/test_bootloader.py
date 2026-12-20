"""Unit tests for BootloaderService."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from freeside_installer.services.runner import CommandRunner
from freeside_installer.services.bootloader import (
    DEFAULT_KERNEL_CMDLINE,
    BootloaderService,
    format_gen0_entry,
)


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
        
        # Verify UKI copy command to /boot/EFI/freeside/ and Type #1 loader entry
        history = self.runner.history
        assert any("cp" in cmd and "/mnt/target/usr/lib/kernel/uki-7.1.3.efi" in cmd and "/mnt/target/boot/EFI/freeside/uki-7.1.3.efi" in cmd for cmd in history)
        assert any("cp" in cmd and "/mnt/target/boot/loader/entries/freeside-gen0.conf" in cmd for cmd in history)
        assert any("mkdir" in cmd and "/mnt/target/boot/loader" in cmd for cmd in history)

    def test_enroll_tpm2(self):
        self.boot.enroll_tpm2("/dev/sda2")
        assert any("systemd-cryptenroll" in cmd for cmd in self.runner.history)

    def test_format_gen0_entry_normalizes_and_strips_rootflags(self):
        entry = format_gen0_entry(
            "uki-7.1.3.efi",
            "  root=gpt-auto\n  rootflags=subvol=@old   rw   quiet  ",
        )
        assert "efi        /EFI/freeside/uki-7.1.3.efi\n" in entry
        assert "options    root=gpt-auto rw quiet rootflags=subvol=@rootfs_gen0\n" in entry
        assert "@old" not in entry

    def test_format_gen0_entry_empty_base(self):
        entry = format_gen0_entry("uki-7.1.3.efi", "   rootflags=subvol=@old  ")
        assert "options    rootflags=subvol=@rootfs_gen0\n" in entry

    def _capture_gen0_entry(self, target_root: Path) -> str:
        captured: dict[str, str] = {}
        orig_run = self.runner.run

        def recording_run(cmd, **kwargs):
            if cmd[0] == "cp" and cmd[2].endswith("freeside-gen0.conf"):
                captured["gen0_conf"] = Path(cmd[1]).read_text(encoding="utf-8")
            return orig_run(cmd, **kwargs)

        with patch.object(self.runner, "run", side_effect=recording_run):
            self.boot.deploy_uki(target_root)
        assert "gen0_conf" in captured
        return captured["gen0_conf"]

    def test_deploy_uki_uses_target_cmdline(self, tmp_path: Path):
        kernel_dir = tmp_path / "usr" / "lib" / "kernel"
        kernel_dir.mkdir(parents=True)
        (kernel_dir / "uki-7.1.3.efi").write_bytes(b"")
        (kernel_dir / "cmdline").write_text(
            "root=gpt-auto   rw\n  rootflags=subvol=@stale   console=ttyS0,115200n8  \n",
            encoding="utf-8",
        )

        gen0_conf = self._capture_gen0_entry(tmp_path)
        assert (
            "options    root=gpt-auto rw console=ttyS0,115200n8 "
            "rootflags=subvol=@rootfs_gen0\n"
        ) in gen0_conf
        assert "@stale" not in gen0_conf

    def test_deploy_uki_falls_back_to_default_cmdline_when_missing(self, tmp_path: Path):
        kernel_dir = tmp_path / "usr" / "lib" / "kernel"
        kernel_dir.mkdir(parents=True)
        (kernel_dir / "uki-7.1.3.efi").write_bytes(b"")

        gen0_conf = self._capture_gen0_entry(tmp_path)
        options_line = next(
            line for line in gen0_conf.splitlines() if line.startswith("options")
        )
        assert "root=gpt-auto" in options_line
        assert "rw" in options_line
        assert "console=ttyS0,115200n8" in options_line
        assert "fsck.mode=skip" in options_line
        assert options_line.endswith("rootflags=subvol=@rootfs_gen0")
        assert DEFAULT_KERNEL_CMDLINE in options_line
