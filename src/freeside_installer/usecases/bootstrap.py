"""Offline hardware provisioning and system bootstrapping from Live ISO.

Coordinates all services to execute the complete Stage 1 bootstrapping pipeline
with transient checkpoint WAL (Write-Ahead Log) logging for resumable installations.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path

from freeside_installer.guards import assert_live_environment
from freeside_installer.models import FreesideInstallation
from freeside_installer.plan_io import write_plan
from freeside_installer.services.bootloader import BootloaderService
from freeside_installer.services.btrfs import BtrfsService
from freeside_installer.services.provisioning import ProvisioningService
from freeside_installer.services.runner import CommandRunner
from freeside_installer.services.seeding import SeedingService
from freeside_installer.services.storage import StorageService

logger = logging.getLogger(__name__)

# Staging paths used during installation
STAGING_POOL_MOUNT = Path("/mnt/freeside-install")
TARGET_ROOT = Path("/mnt/freeside-target")
MAPPER_NAME = "freeside_crypt"
STATE_FILE_PATH = Path("/tmp/freeside-install-state.json")


class InstallStateTracker:
    """Tracks installation progress via a transient JSON state file in tmpfs.

    This enables resume capabilities if the installer crashes mid-run.
    """

    def __init__(self, path: Path = STATE_FILE_PATH, dry_run: bool = False) -> None:
        self.path = path
        self.dry_run = dry_run
        self.state: dict[str, str] = {}
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                self.state = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                logger.warning("Failed to parse existing state file %s; starting fresh.", self.path)
                self.state = {}

    def save(self) -> None:
        if self.dry_run:
            return
        try:
            self.path.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning("Failed to save installation state: %s", exc)

    def is_step_completed(self, step: str) -> bool:
        return self.state.get(step) == "completed"

    def mark_step_completed(self, step: str) -> None:
        self.state[step] = "completed"
        self.save()

    def clear(self) -> None:
        if self.dry_run:
            return
        if self.path.exists():
            try:
                self.path.unlink()
            except OSError:
                pass


def _is_mounted(path: Path) -> bool:
    """Check if a path is currently a mounted directory."""
    try:
        # Check /proc/mounts to see if target is a mountpoint
        mounts = Path("/proc/mounts").read_text(encoding="utf-8")
        # Ensure path matches exact mount point part
        return f" {path.resolve()} " in mounts or f" {path} " in mounts
    except OSError:
        return False


from collections.abc import Callable


def execute_bootstrap(
    plan: FreesideInstallation,
    *,
    passphrase: str = "",
    dry_run: bool = False,
    progress_callback: Callable[[int, int, str], None] | None = None,
    output_callback: Callable[[str], None] | None = None,
) -> None:
    """Execute the complete Stage 1 offline bootstrapping pipeline.

    Coordinates all services in sequence:
      1. Environment guard check (must be on Live ISO)
      2. StorageService: ESP formatting, LUKS2 encryption
      3. BtrfsService: Pool creation, subvolume slicing, mount layout
      4. SeedingService: Archive extraction, UsrMerge symlinks
      5. ProvisioningService: systemd-firstboot, user creation, plan staging
      6. BootloaderService: systemd-boot, UKI, TPM2 enrollment
      7. Cleanup: unmount all, close LUKS (guaranteed via try/finally)
    """
    assert_live_environment()
    plan.validate()

    def report_step(step: int, msg: str) -> None:
        logger.info("Stage 1 / Step %d: %s", step, msg)
        if output_callback:
            output_callback(f"[bold cyan]>>> Step {step}/5: {msg}[/bold cyan]")
        if progress_callback:
            progress_callback(step, 5, msg)

    runner = CommandRunner(dry_run=dry_run, output_callback=output_callback)
    storage = StorageService(runner)
    btrfs = BtrfsService(runner)
    seeding = SeedingService(runner)
    provisioning = ProvisioningService(runner)
    bootloader = BootloaderService(runner)

    mapper_device = f"/dev/mapper/{MAPPER_NAME}"
    create_home = bool(plan.storage.create_btrfs_home_subvolume)

    tracker = InstallStateTracker(dry_run=dry_run)

    try:
        # ── Step 1: Storage Setup ─────────────────────────────────────────
        report_step(1, "Storage setup & LUKS2 encryption")
        if tracker.is_step_completed("storage_setup"):
            # Verify if LUKS mapper is active
            if Path(mapper_device).exists():
                logger.info("Storage already provisioned and LUKS mapper active. Skipping storage setup.")
            else:
                logger.info("Storage format completed previously. Re-opening LUKS container.")
                storage.luks_open(plan.storage.root_partition, MAPPER_NAME, passphrase)
        else:
            if plan.storage.format_efi:
                storage.format_esp(plan.storage.efi_partition)
            storage.set_root_partition_type(plan.storage.root_partition)
            storage.luks_format(plan.storage.root_partition, passphrase)
            storage.luks_open(plan.storage.root_partition, MAPPER_NAME, passphrase)
            tracker.mark_step_completed("storage_setup")

        # ── Step 2: Btrfs Setup ───────────────────────────────────────────
        report_step(2, "Btrfs pool & subvolume slicing")
        if tracker.is_step_completed("btrfs_setup"):
            # Check if mount layout is active
            if _is_mounted(TARGET_ROOT) and _is_mounted(TARGET_ROOT / "var"):
                logger.info("Btrfs subvolumes already mounted. Skipping Btrfs setup.")
            else:
                logger.info("Btrfs subvolumes previously created. Mounting target layout.")
                btrfs.mount_target_layout(mapper_device, TARGET_ROOT, create_home=create_home)
        else:
            btrfs.format_pool(mapper_device)
            btrfs.mount_pool(mapper_device, STAGING_POOL_MOUNT)
            btrfs.create_subvolumes(STAGING_POOL_MOUNT, create_home=create_home)
            btrfs.unmount_all()
            btrfs.mount_target_layout(mapper_device, TARGET_ROOT, create_home=create_home)
            tracker.mark_step_completed("btrfs_setup")

        # Mount EFI System Partition to target root
        if not _is_mounted(TARGET_ROOT / "boot"):
            storage.mount_esp(plan.storage.efi_partition, TARGET_ROOT)

        # ── Step 3: Seeding ───────────────────────────────────────────────
        report_step(3, "Offline core system seeding")
        if tracker.is_step_completed("seeding") and Path(TARGET_ROOT / "usr/bin").exists():
            logger.info("Core system already seeded. Skipping core seeding.")
        else:
            seeding.extract_system_archives(TARGET_ROOT)
            seeding.create_usrmerge_symlinks(TARGET_ROOT)
            tracker.mark_step_completed("seeding")

        # ── Step 4: Provisioning ──────────────────────────────────────────
        report_step(4, "Declarative identity & user provisioning")
        mutable_etc_hostname = TARGET_ROOT / "var" / "lib" / "freeside" / "mutable-etc" / "hostname"
        if tracker.is_step_completed("provisioning") and (
            mutable_etc_hostname.exists() or Path(TARGET_ROOT / "etc/hostname").exists()
        ):
            logger.info("System configuration already provisioned. Skipping provisioning.")
        else:
            if not _is_mounted(TARGET_ROOT / "etc"):
                btrfs.mount_etc_overlay(TARGET_ROOT)
            provisioning.run_firstboot(
                TARGET_ROOT,
                locale=plan.localization.locale,
                timezone=plan.localization.timezone,
                hostname=plan.identity.hostname,
                keymap=plan.localization.keymap,
            )
            provisioning.create_user(
                TARGET_ROOT,
                username=plan.user.username,
                password_hash=plan.user.password_hash,
                home_dir=plan.user.home_dir,
                shell=plan.user.shell,
            )

            # Write plan to a temp file, then stage it
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".toml", delete=False, prefix="freeside-plan-"
            ) as f:
                plan_tmp = Path(f.name)
            write_plan(plan, plan_tmp)
            provisioning.stage_installation_plan(TARGET_ROOT, plan_tmp)
            tracker.mark_step_completed("provisioning")

        # ── Step 5: Bootloader & TPM2 ─────────────────────────────────────
        report_step(5, "Bootloader configuration & TPM2 enrollment")
        if tracker.is_step_completed("bootloader_setup") and Path(TARGET_ROOT / "boot/EFI/Linux/freeside.efi").exists():
            logger.info("Bootloader already configured. Skipping bootloader setup.")
        else:
            bootloader.install_systemd_boot(TARGET_ROOT)
            bootloader.deploy_uki(TARGET_ROOT)
            if plan.crypto.tpm2_enroll:
                bootloader.enroll_tpm2(plan.storage.root_partition)
            tracker.mark_step_completed("bootloader_setup")

        logger.info("Stage 1 complete. Unmounting and sealing.")
        tracker.clear()

    finally:
        # Always clean up active mounts and close LUKS mappers in dependency order:
        # 1. Unmount ESP partition (/mnt/freeside-target/boot)
        # 2. Unmount Btrfs target layout & pool subvolumes (/etc overlay, /home, /var, /mnt/freeside-target)
        # 3. Close LUKS mappers (/dev/mapper/freeside_crypt)
        storage.unmount_all()
        btrfs.unmount_all()
        storage.close_mappers()

