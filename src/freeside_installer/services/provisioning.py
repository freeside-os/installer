"""Provisioning service: offline system user and plan staging.

ProvisioningService handles initializing system users via systemd-sysusers,
creating the admin user account via useradd, and staging the installation
plan. Locale, keymap, timezone, hostname, and machine-id are deferred to
systemd-firstboot.service on the first boot of the installed machine.
"""

from __future__ import annotations

import logging
from pathlib import Path

from freeside_installer.services.runner import CommandRunner

logger = logging.getLogger(__name__)


class ProvisioningService:
    """Provisions system users, admin account, and installation plan offline.

    Locale, keymap, timezone, hostname, and machine-id are configured
    interactively on first boot via systemd-firstboot.service.

    Usage:
        prov = ProvisioningService(runner)
        prov.run_sysusers(target_root)
        prov.create_user(target_root, username="case", ...)
        prov.stage_installation_plan(target_root, plan_path)
    """

    def __init__(self, runner: CommandRunner) -> None:
        self._runner = runner

    def run_sysusers(self, target_root: Path) -> None:
        """Initialize system users and groups via systemd-sysusers."""
        logger.info("Initializing system users and groups via systemd-sysusers...")
        self._runner.run(
            [
                "systemd-sysusers",
                f"--root={target_root}",
            ],
            superuser=True,
        )

    def create_user(
        self,
        target_root: Path,
        *,
        username: str,
        password_hash: str,
        home_dir: str,
        shell: str,
    ) -> None:
        """Create an admin user account offline via useradd --root."""
        logger.info("Creating user account: %s", username)
        self._runner.run(
            [
                "useradd",
                "--root", str(target_root),
                "--create-home",
                "--home-dir", home_dir,
                "--shell", shell,
                "--groups", "wheel,video,audio,render",
                "--password", password_hash,
                username,
            ],
            superuser=True,
        )

    def stage_installation_plan(self, target_root: Path, plan_path: Path) -> None:
        """Copy the installation plan TOML to the target's /var/lib/freeside/."""
        dest_dir = target_root / "var" / "lib" / "freeside"
        dest_file = dest_dir / "installation-plan.toml"
        logger.info("Staging installation plan → %s", dest_file)
        self._runner.run(["mkdir", "-p", str(dest_dir)], superuser=True)
        self._runner.run(["cp", str(plan_path), str(dest_file)], superuser=True)
