"""Provisioning service: offline system user and plan staging.

ProvisioningService handles initializing system users via systemd-sysusers,
creating the admin user account via useradd, and staging the installation
plan. Locale, keymap, timezone, hostname, and machine-id are deferred to
systemd-firstboot.service on the first boot of the installed machine.
"""

from __future__ import annotations

import json
import logging
import tempfile
import time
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
        """Copy the installation plan TOML to the target's /var/lib/freeside/ with mode 0600."""
        dest_dir = target_root / "var" / "lib" / "freeside"
        dest_file = dest_dir / "installation-plan.toml"
        logger.info("Staging installation plan → %s", dest_file)
        self._runner.run(["mkdir", "-p", str(dest_dir)], superuser=True)
        self._runner.run(["cp", "-p", str(plan_path), str(dest_file)], superuser=True)
        self._runner.run(["chmod", "0600", str(dest_file)], superuser=True)

    def seed_straylight_desired_state(
        self,
        target_root: Path,
        *,
        profile: str,
        repo_url: str | None = None,
    ) -> None:
        """Seed /etc/freeside/packages.toml on the target root (OverlayFS upperdir)."""
        lines = [
            "[system]",
            f"profile = {json.dumps(profile)}",
        ]
        if repo_url:
            lines.append(f"repo = {json.dumps(repo_url)}")
        lines.extend(["", "[packages]", "apps = []", ""])
        content = "\n".join(lines)

        dest_dir = target_root / "etc" / "freeside"
        dest_file = dest_dir / "packages.toml"
        logger.info("Seeding desired state → %s (profile=%s)", dest_file, profile)
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".toml", delete=False, prefix="freeside-packages-", encoding="utf-8"
        ) as f:
            f.write(content)
            tmp_path = Path(f.name)
        try:
            self._runner.run(["mkdir", "-p", str(dest_dir)], superuser=True)
            self._runner.run(["cp", str(tmp_path), str(dest_file)], superuser=True)
            self._runner.run(["chmod", "0644", str(dest_file)], superuser=True)
        finally:
            tmp_path.unlink(missing_ok=True)

    def seed_initial_tree_ledger(
        self,
        target_root: Path,
        *,
        profile: str = "core",
    ) -> None:
        """Seed /usr/lib/freeside/state.toml reflecting Gen 0 db/*.files packages."""
        db_dir = target_root / "usr" / "lib" / "freeside" / "db"
        pkg_names: list[str] = []
        if db_dir.is_dir():
            pkg_names = sorted(p.stem for p in db_dir.glob("*.files"))

        synced_at = str(int(time.time()))
        lines = [
            'branch = "main"',
            'tree = "gen0"',
            f"profile = {json.dumps(profile)}",
            f"synced_at = {json.dumps(synced_at)}",
            "",
        ]
        for pkg in pkg_names:
            lines.extend(
                [
                    f"[packages.{json.dumps(pkg)}]",
                    'version = "0.0.0"',
                    'sha256 = ""',
                    "",
                ]
            )
        content = "\n".join(lines)

        dest_dir = target_root / "usr" / "lib" / "freeside"
        dest_file = dest_dir / "state.toml"
        logger.info("Seeding Gen 0 state ledger → %s (%d packages)", dest_file, len(pkg_names))
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".toml", delete=False, prefix="freeside-tree-", encoding="utf-8"
        ) as f:
            f.write(content)
            tmp_path = Path(f.name)
        try:
            self._runner.run(["mkdir", "-p", str(dest_dir)], superuser=True)
            self._runner.run(["cp", str(tmp_path), str(dest_file)], superuser=True)
            self._runner.run(["chmod", "0644", str(dest_file)], superuser=True)
        finally:
            tmp_path.unlink(missing_ok=True)

    def _list_regular_files(self, directory: Path, pattern: str) -> list[Path]:
        """List non-symlink regular files matching pattern, falling back to superuser find on PermissionError."""
        try:
            if not directory.is_dir():
                return []
            return sorted(
                p for p in directory.glob(pattern) if not p.is_symlink() and p.is_file()
            )
        except PermissionError:
            result = self._runner.run(
                ["find", str(directory), "-maxdepth", "1", "-type", "f", "-name", pattern],
                superuser=True,
                capture=True,
                check=False,
            )
            if result.returncode != 0 or not result.stdout:
                return []
            return sorted(Path(line.strip()) for line in result.stdout.splitlines() if line.strip())
        except OSError:
            return []

    def copy_network_config(
        self,
        target_root: Path,
        *,
        iwd_dir: Path = Path("/var/lib/iwd"),
        network_dir: Path = Path("/etc/systemd/network"),
    ) -> int:
        """Carry over Live ISO Wi-Fi (.psk) and systemd-networkd (.network) configs to target."""
        copied = 0

        psk_files = self._list_regular_files(iwd_dir, "*.psk")
        if psk_files:
            dest_iwd = target_root / "var" / "lib" / "iwd"
            self._runner.run(["mkdir", "-p", str(dest_iwd)], superuser=True)
            self._runner.run(["chmod", "0700", str(dest_iwd)], superuser=True)
            for src in psk_files:
                dst = dest_iwd / src.name
                self._runner.run(["cp", "-p", "--", str(src), str(dst)], superuser=True)
                self._runner.run(["chmod", "0600", "--", str(dst)], superuser=True)
                copied += 1

        net_files = self._list_regular_files(network_dir, "*.network")
        if net_files:
            dest_net = (
                target_root / "var" / "lib" / "freeside" / "mutable-etc" / "systemd" / "network"
            )
            self._runner.run(["mkdir", "-p", str(dest_net)], superuser=True)
            self._runner.run(["chmod", "0755", str(dest_net)], superuser=True)
            for src in net_files:
                dst = dest_net / src.name
                self._runner.run(["cp", "-p", "--", str(src), str(dst)], superuser=True)
                self._runner.run(["chmod", "0644", "--", str(dst)], superuser=True)
                copied += 1

        if copied:
            logger.info("Carried over %d network configuration file(s) to target", copied)
        return copied
