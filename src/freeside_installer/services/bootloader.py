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

    def deploy_kernel_initramfs(self, target_root: Path, root_partition: str) -> None:
        """Copy kernel and initramfs to target's ESP, and write bootloader configs."""
        # 1. Copy Kernel
        kernel_src = target_root / "usr" / "lib" / "freeside" / "linux" / "kernel" / "vmlinuz"
        kernel_dest = target_root / "boot" / "vmlinuz"
        logger.info("Deploying kernel: %s → %s", kernel_src, kernel_dest)
        self._runner.run(["cp", str(kernel_src), str(kernel_dest)], superuser=True)

        # 2. Copy Initramfs
        initrd_src = target_root / "usr" / "lib" / "freeside" / "initramfs.cpio"
        initrd_dest = target_root / "boot" / "initramfs.cpio"
        logger.info("Deploying initramfs: %s → %s", initrd_src, initrd_dest)
        self._runner.run(["cp", str(initrd_src), str(initrd_dest)], superuser=True)

        # 3. Create loader.conf
        import tempfile
        loader_conf = "default freeside\ntimeout 3\n"
        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write(loader_conf)
            loader_tmp = Path(f.name)
        try:
            self._runner.run(["mkdir", "-p", f"{target_root}/boot/loader"], superuser=True)
            self._runner.run(["cp", str(loader_tmp), f"{target_root}/boot/loader/loader.conf"], superuser=True)
        finally:
            if loader_tmp.exists():
                loader_tmp.unlink()

        # 4. Resolve LUKS UUID
        luks_uuid = self._get_luks_uuid(root_partition)

        # 5. Create loader entry freeside.conf
        entry_conf = (
            "title   Freeside OS\n"
            "linux   /vmlinuz\n"
            "initrd  /initramfs.cpio\n"
            f"options rd.luks.name={luks_uuid}=freeside_crypt root=/dev/mapper/freeside_crypt rootflags=subvol=@usr_gen0 systemd.mask=sysroot.mount systemd.mask=run-initramfs-live.mount console=ttyS0,115200 earlyprintk=serial,ttyS0,115200\n"
        )
        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write(entry_conf)
            entry_tmp = Path(f.name)
        try:
            self._runner.run(["mkdir", "-p", f"{target_root}/boot/loader/entries"], superuser=True)
            self._runner.run(["cp", str(entry_tmp), f"{target_root}/boot/loader/entries/freeside.conf"], superuser=True)
        finally:
            if entry_tmp.exists():
                entry_tmp.unlink()

    def _get_luks_uuid(self, device: str) -> str:
        """Retrieve the UUID of the LUKS partition."""
        if self._runner.dry_run:
            return "12345678-abcd-1234-abcd-1234567890ab"

        # Try block devices enum first
        from freeside_installer.utils.block_devices import enumerate_block_devices
        for dev in enumerate_block_devices():
            if dev.path == device and dev.uuid:
                return dev.uuid

        # Fallback to cryptsetup
        res = self._runner.run(
            ["cryptsetup", "luksUUID", device],
            superuser=True,
            capture=True,
        )
        return res.stdout.strip()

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
