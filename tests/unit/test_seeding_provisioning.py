"""Unit tests for SeedingService and ProvisioningService."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from freeside_installer.services.runner import CommandRunner
from freeside_installer.services.seeding import SeedingService
from freeside_installer.services.provisioning import ProvisioningService


class TestSeedingService:
    def setup_method(self):
        self.runner = CommandRunner(dry_run=True)
        self.seeding = SeedingService(self.runner)

    def test_validate_archives_raises_when_missing(self):
        with patch.object(Path, "exists", return_value=False):
            with pytest.raises(FileNotFoundError, match="freeside"):
                self.seeding.validate_archives()

    def test_validate_archives_passes_when_present(self):
        with patch.object(Path, "exists", return_value=True):
            self.seeding.validate_archives()  # Should not raise

    def test_extract_archives_produces_two_tar_commands(self):
        self.seeding.extract_system_archives(Path("/mnt/target"))
        tar_cmds = [h for h in self.runner.history if "tar" in h]
        assert len(tar_cmds) == 2
        # Both must reference /mnt/target
        assert all("/mnt/target" in c for c in tar_cmds)
        # Both must use --zstd
        assert all("--zstd" in c for c in tar_cmds)

    def test_extract_base_archive_first(self):
        self.seeding.extract_system_archives(Path("/mnt/target"))
        tar_cmds = [h for h in self.runner.history if "tar" in h]
        assert "freeside-base-v1.tar.zst" in " ".join(tar_cmds[0])
        assert "freeside-system-v1.tar.zst" in " ".join(tar_cmds[1])

    def test_usrmerge_symlinks_created(self, tmp_path: Path):
        seeding = SeedingService(CommandRunner(dry_run=True))
        seeding.create_usrmerge_symlinks(tmp_path)
        assert (tmp_path / "bin").is_symlink()
        assert (tmp_path / "sbin").is_symlink()
        assert (tmp_path / "lib").is_symlink()
        assert (tmp_path / "lib64").is_symlink()
        assert os.readlink(tmp_path / "bin") == "usr/bin"
        assert os.readlink(tmp_path / "sbin") == "usr/bin"
        assert os.readlink(tmp_path / "lib") == "usr/lib"
        assert os.readlink(tmp_path / "lib64") == "usr/lib"

    def test_usrmerge_skips_existing_symlinks(self, tmp_path: Path):
        """Should not raise if symlink already exists."""
        (tmp_path / "bin").symlink_to("usr/bin")
        seeding = SeedingService(CommandRunner(dry_run=True))
        seeding.create_usrmerge_symlinks(tmp_path)  # Should not raise


class TestProvisioningService:
    def setup_method(self):
        self.runner = CommandRunner(dry_run=True)
        self.prov = ProvisioningService(self.runner)

    def test_run_sysusers_command(self):
        self.prov.run_sysusers(Path("/mnt/target"))
        assert len(self.runner.history) == 1
        sysusers_cmd = self.runner.history[0]
        assert "systemd-sysusers" in sysusers_cmd
        assert "--root=/mnt/target" in sysusers_cmd
        assert not any("systemd-firstboot" in cmd for cmd in self.runner.history)

    def test_create_user_command(self):
        self.prov.create_user(
            Path("/mnt/target"),
            username="case",
            password_hash="$6$hash",
            home_dir="/home/case",
            shell="/bin/fish",
        )
        cmd = self.runner.history[0]
        assert "useradd" in cmd
        assert "--root" in cmd
        assert "/mnt/target" in cmd
        assert "--create-home" in cmd
        assert "--groups" in cmd
        groups_idx = cmd.index("--groups")
        assert "wheel" in cmd[groups_idx + 1]
        assert "case" == cmd[-1]

    def test_stage_installation_plan_commands(self):
        self.prov.stage_installation_plan(Path("/mnt/target"), Path("/tmp/plan.toml"))
        cmds = self.runner.history
        # First: mkdir -p
        assert any("mkdir" in c for c in cmds)
        # Second: cp -p
        assert any("cp" in c for c in cmds)
        cp_cmd = next(c for c in cmds if "cp" in c)
        assert "/tmp/plan.toml" in cp_cmd
        assert "installation-plan.toml" in cp_cmd[-1]
        # Third: chmod 0600
        chmod_cmd = next(c for c in cmds if "chmod" in c)
        assert "0600" in chmod_cmd
        assert "installation-plan.toml" in chmod_cmd[-1]

    def test_copy_network_config_carries_over_iwd_and_networkd_files(self, tmp_path: Path):
        target_root = tmp_path / "target"
        iwd_dir = tmp_path / "iwd"
        network_dir = tmp_path / "network"
        iwd_dir.mkdir()
        network_dir.mkdir()
        (iwd_dir / "FreesideNet.psk").write_text("[Security]\nPassphrase=secret\n", encoding="utf-8")
        (iwd_dir / "symlink.psk").symlink_to("/etc/shadow")
        (network_dir / "90-static.network").write_text("[Match]\nName=eth0\n", encoding="utf-8")

        prov = ProvisioningService(self.runner)
        copied = prov.copy_network_config(target_root, iwd_dir=iwd_dir, network_dir=network_dir)

        assert copied == 2
        cmds = self.runner.history
        assert not any("symlink.psk" in arg for c in cmds for arg in c)
        assert any(
            c[-4:] == ["cp", "-p", "--", str(iwd_dir / "FreesideNet.psk"), str(target_root / "var/lib/iwd/FreesideNet.psk")]
            or (
                "cp" in c
                and "--" in c
                and str(iwd_dir / "FreesideNet.psk") in c
                and str(target_root / "var/lib/iwd/FreesideNet.psk") in c
            )
            for c in cmds
        )
        assert any(
            "chmod" in c and "0600" in c and "--" in c and str(target_root / "var/lib/iwd/FreesideNet.psk") in c
            for c in cmds
        )
        assert any(
            "cp" in c
            and "--" in c
            and str(network_dir / "90-static.network") in c
            and str(target_root / "var/lib/freeside/mutable-etc/systemd/network/90-static.network") in c
            for c in cmds
        )
        assert any(
            "chmod" in c
            and "0644" in c
            and "--" in c
            and str(target_root / "var/lib/freeside/mutable-etc/systemd/network/90-static.network") in c
            for c in cmds
        )

    def test_copy_network_config_falls_back_on_permission_error(self, tmp_path: Path):
        target_root = tmp_path / "target"
        iwd_dir = tmp_path / "iwd"
        iwd_dir.mkdir()

        runner = CommandRunner(dry_run=False)
        prov = ProvisioningService(runner)

        fake_find_res = MagicMock(returncode=0, stdout=f"{iwd_dir / 'MyNet.psk'}\n")
        with (
            patch.object(Path, "is_dir", side_effect=[PermissionError("denied"), False]),
            patch.object(runner, "run", side_effect=[fake_find_res, MagicMock(), MagicMock(), MagicMock(), MagicMock()]) as mock_run,
        ):
            copied = prov.copy_network_config(target_root, iwd_dir=iwd_dir, network_dir=tmp_path / "missing")

        assert copied == 1
        find_cmd = mock_run.call_args_list[0].args[0]
        assert find_cmd[:3] == ["find", str(iwd_dir), "-maxdepth"]

    def test_seed_straylight_desired_state_commands_and_content(self, tmp_path: Path):
        real_runner = CommandRunner(dry_run=False)
        prov = ProvisioningService(real_runner)
        target_root = tmp_path / "target"
        target_root.mkdir()

        with patch("freeside_installer.services.runner.CommandRunner.run") as mock_run:
            # Capture temp file contents before it is unlinked
            written_bodies: list[str] = []

            def side_effect(cmd, **_kwargs):
                if cmd[0] == "cp":
                    written_bodies.append(Path(cmd[1]).read_text(encoding="utf-8"))

            mock_run.side_effect = side_effect
            prov.seed_straylight_desired_state(target_root, profile="dev")

        assert len(written_bodies) == 1
        parsed = tomllib.loads(written_bodies[0])
        assert parsed["system"]["profile"] == "dev"
        assert parsed["packages"]["apps"] == []

    def test_seed_initial_tree_ledger_includes_db_packages(self, tmp_path: Path):
        target_root = tmp_path / "target"
        db_dir = target_root / "usr" / "lib" / "freeside" / "db"
        db_dir.mkdir(parents=True)
        (db_dir / "musl.files").write_text("usr/lib/libc.so\n", encoding="utf-8")
        (db_dir / "freeside-installer.files").write_text("usr/bin/freeside-install\n", encoding="utf-8")

        prov = ProvisioningService(CommandRunner(dry_run=False))
        written_bodies: list[str] = []

        with patch("freeside_installer.services.runner.CommandRunner.run") as mock_run:
            def side_effect(cmd, **_kwargs):
                if cmd[0] == "cp":
                    written_bodies.append(Path(cmd[1]).read_text(encoding="utf-8"))

            mock_run.side_effect = side_effect
            prov.seed_initial_tree_ledger(target_root, profile="core")

        assert len(written_bodies) == 1
        parsed = tomllib.loads(written_bodies[0])
        assert parsed["tree"] == "gen0"
        assert parsed["profile"] == "core"
        assert set(parsed["packages"].keys()) == {"freeside-installer", "musl"}
