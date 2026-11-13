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

        No loader entries are created — systemd-boot auto-discovers UKIs
        in /EFI/Linux/ as Type #2 boot entries. Root discovery is handled
        by systemd-gpt-auto-generator via the Discoverable Partitions Spec.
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

        # 2. Create ESP target directories
        esp_linux_dir = target_root / "boot" / "EFI" / "Linux"
        esp_boot_dir = target_root / "boot" / "EFI" / "BOOT"
        self._runner.run(["mkdir", "-p", str(esp_linux_dir)], superuser=True)
        self._runner.run(["mkdir", "-p", str(esp_boot_dir)], superuser=True)

        # 3. Copy UKI binary to ESP
        uki_linux_dest = esp_linux_dir / "freeside.efi"
        uki_boot_dest = esp_boot_dir / "BOOTX64.EFI"
        logger.info("Deploying UKI to ESP Linux directory: %s → %s", uki_src, uki_linux_dest)
        self._runner.run(["cp", str(uki_src), str(uki_linux_dest)], superuser=True)
        self._runner.run(["cp", str(uki_src), str(uki_boot_dest)], superuser=True)

        # 4. Create minimal loader.conf (just timeout, no default needed —
        #    systemd-boot auto-discovers UKIs in /EFI/Linux/)
        import tempfile
        loader_conf = "timeout 3\n"
        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write(loader_conf)
            loader_tmp = Path(f.name)
        try:
            self._runner.run(["mkdir", "-p", f"{target_root}/boot/loader"], superuser=True)
            self._runner.run(["cp", str(loader_tmp), f"{target_root}/boot/loader/loader.conf"], superuser=True)
        finally:
            if loader_tmp.exists():
                loader_tmp.unlink()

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

