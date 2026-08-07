"""Storage service: LUKS2 encryption and ESP partition management.

StorageService encapsulates all disk-level cryptographic and partition
formatting operations. It tracks active LUKS mappers internally so
cleanup is self-contained.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from freeside_installer.services.runner import CommandRunner

logger = logging.getLogger(__name__)

# GPT partition type UUID for Linux root (x86-64) per Discoverable Partitions Spec.
# systemd-gpt-auto-generator uses this to auto-discover the root partition.
LINUX_ROOT_X86_64_TYPE = "4f68bce3-e8cd-4db1-96e7-fbcaf984b709"


class StorageService:
    """Manages LUKS2 encryption and ESP formatting.

    Tracks active LUKS mapper names internally. Call close_all() in a
    finally block to guarantee cleanup even on partial failures.

    Usage:
        storage = StorageService(runner)
        storage.format_esp("/dev/nvme0n1p1")
        storage.luks_format("/dev/nvme0n1p2", passphrase="...")
        storage.luks_open("/dev/nvme0n1p2", "freeside_crypt", passphrase="...")
        # ... do work ...
        storage.close_all()
    """

    def __init__(self, runner: CommandRunner) -> None:
        self._runner = runner
        self._active_mappers: list[str] = []
        self._active_mounts: list[Path] = []

    @property
    def active_mappers(self) -> list[str]:
        """Currently open LUKS mapper names."""
        return list(self._active_mappers)

    def format_esp(self, device: str) -> None:
        """Format a partition as FAT32 for the EFI System Partition."""
        logger.info("Formatting ESP: %s", device)
        self._runner.run(["mkfs.vfat", "-F32", device], superuser=True)

    def mount_esp(self, device: str, target_root: Path) -> None:
        """Mount the EFI System Partition to target_root/boot with secure permissions."""
        boot_dir = target_root / "boot"
        logger.info("Mounting ESP %s → %s", device, boot_dir)
        self._runner.run(["mkdir", "-p", str(boot_dir)], superuser=True)
        self._runner.run(
            ["mount", "-o", "umask=0077,shortname=winnt", device, str(boot_dir)],
            superuser=True,
        )
        self._active_mounts.append(boot_dir)

    def set_root_partition_type(self, device: str) -> None:
        """Set GPT partition type to Linux root (x86-64) for auto-discovery.

        Uses sfdisk to set the Discoverable Partitions Specification type UUID
        so systemd-gpt-auto-generator can find and mount the root partition
        without explicit kernel cmdline parameters.
        """
        match = re.match(r"^(/dev/(?:sd[a-z]+|nvme\d+n\d+|vd[a-z]+))p?(\d+)$", device)
        if not match:
            raise ValueError(
                f"Cannot parse disk and partition number from device: {device!r}"
            )
        disk, partnum = match.group(1), match.group(2)
        logger.info(
            "Setting GPT type on %s partition %s to Linux root (x86-64): %s",
            disk, partnum, LINUX_ROOT_X86_64_TYPE,
        )
        self._runner.run(
            ["sfdisk", "--part-type", disk, partnum, LINUX_ROOT_X86_64_TYPE],
            superuser=True,
        )


    def luks_format(self, device: str, passphrase: str) -> None:
        """Initialize LUKS2 encryption with argon2id on a partition."""
        logger.info("Formatting LUKS2 container: %s", device)
        self._runner.run(
            [
                "cryptsetup", "luksFormat",
                "--type", "luks2",
                "--pbkdf", "argon2id",
                "--batch-mode",
                device,
            ],
            superuser=True,
            stdin_data=passphrase,
        )

    def luks_open(self, device: str, mapper_name: str, passphrase: str) -> None:
        """Open a LUKS container and track the mapper name for cleanup."""
        logger.info("Opening LUKS container %s → /dev/mapper/%s", device, mapper_name)
        self._runner.run(
            ["cryptsetup", "open", device, mapper_name],
            superuser=True,
            stdin_data=passphrase,
        )
        self._active_mappers.append(mapper_name)

    def luks_close(self, mapper_name: str) -> None:
        """Close a specific LUKS mapper and remove it from tracking."""
        logger.info("Closing LUKS mapper: %s", mapper_name)
        self._runner.run(["cryptsetup", "close", mapper_name], superuser=True)
        if mapper_name in self._active_mappers:
            self._active_mappers.remove(mapper_name)

    def unmount_all(self) -> None:
        """Unmount any active ESP mounts in reverse order."""
        for mount in reversed(list(self._active_mounts)):
            try:
                self._runner.run(["umount", str(mount)], superuser=True, check=False)
            except Exception:
                pass
        self._active_mounts.clear()

    def close_mappers(self) -> None:
        """Close all active LUKS mappers in reverse order."""
        for mapper in reversed(list(self._active_mappers)):
            try:
                self.luks_close(mapper)
            except Exception:
                logger.warning("Failed to close LUKS mapper: %s", mapper)

    def close_all(self) -> None:
        """Unmount active ESP mounts and close all active mappers."""
        self.unmount_all()
        self.close_mappers()

