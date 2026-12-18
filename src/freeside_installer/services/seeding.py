"""Seeding service: offline system archive extraction.

SeedingService handles extracting the base system archives from the
Live ISO media into the target root, and creating UsrMerge symlinks.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from freeside_installer.services.runner import CommandRunner

logger = logging.getLogger(__name__)

# Paths to system archives on the Live ISO media
ISO_IMAGES_ROOT = Path("/usr/lib/freeside/images")
BASE_ARCHIVE = ISO_IMAGES_ROOT / "freeside-base-v1.tar.zst"
SYSTEM_ARCHIVE = ISO_IMAGES_ROOT / "freeside-system-v1.tar.zst"


class SeedingService:
    """Extracts offline system archives into the target root.

    Validates archive existence before attempting extraction.
    Creates the UsrMerge symlink topology after extraction.

    Usage:
        seeding = SeedingService(runner)
        seeding.validate_archives()
        seeding.extract_system_archives(target_root)
        seeding.create_usrmerge_symlinks(target_root)
    """

    def __init__(self, runner: CommandRunner) -> None:
        self._runner = runner

    def validate_archives(self) -> None:
        """Verify that required system archives exist on the Live ISO."""
        for archive in (BASE_ARCHIVE, SYSTEM_ARCHIVE):
            if not archive.exists():
                raise FileNotFoundError(
                    f"Required system archive not found: {archive}\n"
                    "Is the installer running from the Freeside Live ISO?"
                )
        logger.info("System archives validated: %s, %s", BASE_ARCHIVE, SYSTEM_ARCHIVE)

    def extract_system_archives(self, target_root: Path) -> None:
        """Extract base and system archives into the target root."""
        for archive in (BASE_ARCHIVE, SYSTEM_ARCHIVE):
            logger.info("Extracting %s → %s", archive.name, target_root)
            self._runner.run(
                ["tar", "--zstd", "-xf", str(archive), "-C", str(target_root)],
                superuser=True,
            )

    def create_usrmerge_symlinks(self, target_root: Path) -> None:
        """Create UsrMerge symlinks (bin→usr/bin, sbin→usr/bin, lib→usr/lib, lib64→usr/lib).

        Uses relative symlink targets matching fstools USRMERGE_SYMLINKS.
        """
        links = {
            "bin": "usr/bin",
            "sbin": "usr/bin",
            "lib": "usr/lib",
            "lib64": "usr/lib",
        }
        use_privileged_ln = not self._runner.dry_run and not os.access(target_root, os.W_OK)
        for link_name, target in links.items():
            link_path = target_root / link_name
            if link_path.exists() or link_path.is_symlink():
                logger.debug("Symlink already exists, skipping: %s", link_path)
                continue
            logger.info("Creating UsrMerge symlink: %s → %s", link_path, target)
            if use_privileged_ln:
                self._runner.run(["ln", "-s", target, str(link_path)], superuser=True)
            elif target_root.is_dir():
                os.symlink(target, link_path)

    def install_stage2_installer(
        self,
        target_root: Path,
        search_dirs: tuple[Path, ...] = (
            Path("/var/cache/straylight/packages"),
            Path("/var/cache/freeside/packages"),
            Path("/usr/lib/freeside/packages"),
        ),
    ) -> bool:
        """Install the freeside-installer package onto target_root for Stage 2.

        Searches search_dirs for freeside-installer-*.tar.gz and extracts it via
        `straylight pkg install --root` so Stage 2 (freeside-post-install.service)
        runs on first boot and is cleanly removed on the subsequent `straylight sync`.
        """
        candidates: list[Path] = []
        seen_realpaths: set[Path] = set()
        for directory in search_dirs:
            if directory.is_dir():
                for match in directory.glob("freeside-installer-*.tar.gz"):
                    resolved = match.resolve()
                    if resolved not in seen_realpaths:
                        seen_realpaths.add(resolved)
                        candidates.append(match)

        if not candidates:
            logger.warning(
                "freeside-installer tarball not found in %s; skipping Stage 2 installer seeding",
                ", ".join(str(d) for d in search_dirs),
            )
            return False

        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        tarball = candidates[0]
        logger.info("Installing Stage 2 package %s → %s", tarball, target_root)
        self._runner.run(
            [
                "straylight",
                "pkg",
                "install",
                "--root",
                str(target_root),
                str(tarball),
            ],
            superuser=True,
        )
        return True
