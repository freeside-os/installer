"""Bootloader service: systemd-boot, UKI deployment, and TPM2 enrollment.

BootloaderService handles installing the bootloader to the ESP,
deploying the Unified Kernel Image, and optionally enrolling
TPM2 hardware keys for automatic LUKS unsealing.
"""

from __future__ import annotations

import logging
from pathlib import Path

from freeside_installer.services.runner import CommandRunner

logger = logging.getLogger(__name__)


class BootloaderService:
    """Manages systemd-boot installation, UKI deployment, and TPM2 enrollment.

    Usage:
        boot = BootloaderService(runner)
        boot.install_systemd_boot(target_root)
        boot.deploy_uki(target_root)
        boot.enroll_tpm2("/dev/nvme0n1p2")
    """

    def __init__(self, runner: CommandRunner) -> None:
        self._runner = runner

    def install_systemd_boot(self, target_root: Path) -> None:
        """Install systemd-boot to the target's ESP."""
        logger.info("Installing systemd-boot to %s/boot", target_root)
        self._runner.run(
            ["bootctl", f"--path={target_root}/boot", "install"],
            superuser=True,
        )

    def deploy_uki(self, target_root: Path) -> None:
        """Discover pre-assembled UKI PE binary in target rootfs and deploy to ESP.

        Stages the UKI at /boot/EFI/freeside/uki-<kver>.efi and creates the initial
        Type #1 loader entry (/boot/loader/entries/freeside-gen0.conf) with
        ``options rootflags=subvol=@rootfs_gen0`` per FLIP-0002 Phase 1.
        """
        # 1. Search for pre-compiled UKI under target's /usr/lib/kernel/
        kernel_dir = target_root / "usr" / "lib" / "kernel"
        uki_candidates = list(kernel_dir.glob("uki-*.efi")) + list(kernel_dir.glob("*.efi"))
        if not uki_candidates:
            uki_candidates = list((target_root / "boot").glob("*.efi"))

        if not uki_candidates:
            if self._runner.dry_run:
                uki_src = kernel_dir / "uki-7.1.3.efi"
            else:
                raise RuntimeError(f"No UKI binary (.efi) found under {kernel_dir}")
        else:
            uki_src = uki_candidates[0]
        logger.info("Discovered UKI binary: %s", uki_src)

        # 2. Create ESP target directories (/boot/EFI/freeside and /boot/loader/entries)
        esp_freeside_dir = target_root / "boot" / "EFI" / "freeside"
        entries_dir = target_root / "boot" / "loader" / "entries"
        self._runner.run(["mkdir", "-p", str(esp_freeside_dir)], superuser=True)
        self._runner.run(["mkdir", "-p", str(entries_dir)], superuser=True)

        # 3. Copy UKI binary to deduplicated ESP freeside directory
        uki_dest = esp_freeside_dir / uki_src.name
        logger.info("Deploying UKI to ESP freeside directory: %s → %s", uki_src, uki_dest)
        self._runner.run(["cp", str(uki_src), str(uki_dest)], superuser=True)

        # 4. Write loader.conf and initial freeside-gen0.conf Type #1 entry
        import tempfile
        loader_conf = "timeout 3\ndefault freeside-*\n"
        gen0_conf = (
            "title      Freeside OS (Generation 0)\n"
            "version    0\n"
            "sort-key   freeside\n"
            f"efi        /EFI/freeside/{uki_src.name}\n"
            "options    rootflags=subvol=@rootfs_gen0\n"
        )
        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write(loader_conf)
            loader_tmp = Path(f.name)
        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write(gen0_conf)
            entry_tmp = Path(f.name)
        try:
            self._runner.run(["mkdir", "-p", f"{target_root}/boot/loader"], superuser=True)
            self._runner.run(["cp", str(loader_tmp), f"{target_root}/boot/loader/loader.conf"], superuser=True)
            self._runner.run(["cp", str(entry_tmp), f"{entries_dir}/freeside-gen0.conf"], superuser=True)
        finally:
            if loader_tmp.exists():
                loader_tmp.unlink()
            if entry_tmp.exists():
                entry_tmp.unlink()

    def enroll_tpm2(self, device: str) -> None:
        """Enroll TPM2 hardware keys for automatic LUKS2 unsealing."""
        logger.info("Enrolling TPM2 on %s", device)
        self._runner.run(
            [
                "systemd-cryptenroll",
                "--tpm2-device=auto",
                "--tpm2-pcrs=0+7",
                device,
            ],
            superuser=True,
        )

