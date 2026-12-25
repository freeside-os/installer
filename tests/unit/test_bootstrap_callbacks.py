"""Unit tests for execute_bootstrap progress and output callbacks."""

from freeside_installer.models import FreesideInstallation
from freeside_installer.usecases.bootstrap import execute_bootstrap


def test_execute_bootstrap_callbacks(monkeypatch):
    """Verify execute_bootstrap invokes progress_callback and output_callback."""
    monkeypatch.setenv("FREESIDE_LIVE", "1")

    progress_calls = []
    output_lines = []

    def progress_cb(step: int, total: int, desc: str) -> None:
        progress_calls.append((step, total, desc))

    def output_cb(line: str) -> None:
        output_lines.append(line)

    from unittest.mock import patch
    from freeside_installer.models import IdentityConfig, StorageConfig, UserConfig

    plan = FreesideInstallation(
        storage=StorageConfig(
            efi_partition="/dev/nvme0n1p1",
            root_partition="/dev/nvme0n1p2",
            format_efi=True,
            create_btrfs_home_subvolume=True,
        ),
        identity=IdentityConfig(profile="desktop"),
        user=UserConfig(
            username="testuser",
            password_hash="$6$saltsaltsalt$hashhashhash",
            home_dir="/home/testuser",
            shell="/bin/fish",
        ),
    )
    with patch("freeside_installer.services.seeding.SeedingService.create_usrmerge_symlinks"):
        execute_bootstrap(
            plan,
            passphrase="secretpassphrase",
            dry_run=True,
            progress_callback=progress_cb,
            output_callback=output_cb,
        )

    # Should report all 5 stages
    assert len(progress_calls) == 5
    steps = [p[0] for p in progress_calls]
    assert steps == [1, 2, 3, 4, 5]
    totals = [p[1] for p in progress_calls]
    assert totals == [5, 5, 5, 5, 5]

    # Output lines should contain command outputs / step logs
    assert len(output_lines) > 0
    assert any("Step 1/5" in line for line in output_lines)
    assert any("Step 5/5" in line for line in output_lines)


def test_execute_bootstrap_mounts_and_unmounts_etc_overlay(monkeypatch):
    """Verify execute_bootstrap mounts /etc OverlayFS before provisioning and unmounts it before /var and root."""
    monkeypatch.setenv("FREESIDE_LIVE", "1")

    from unittest.mock import patch
    from freeside_installer.models import IdentityConfig, StorageConfig, UserConfig
    from freeside_installer.services.runner import CommandRunner

    recorded_cmds: list[list[str]] = []
    orig_run = CommandRunner.run

    def spy_run(self, cmd, *args, **kwargs):
        recorded_cmds.append(list(cmd))
        return orig_run(self, cmd, *args, **kwargs)

    plan = FreesideInstallation(
        storage=StorageConfig(
            efi_partition="/dev/nvme0n1p1",
            root_partition="/dev/nvme0n1p2",
            format_efi=True,
            create_btrfs_home_subvolume=True,
        ),
        identity=IdentityConfig(profile="desktop"),
        user=UserConfig(
            username="testuser",
            password_hash="$6$saltsaltsalt$hashhashhash",
            home_dir="/home/testuser",
            shell="/bin/fish",
        ),
    )

    with (
        patch("freeside_installer.services.seeding.SeedingService.create_usrmerge_symlinks"),
        patch.object(CommandRunner, "run", autospec=True, side_effect=spy_run),
    ):
        execute_bootstrap(
            plan,
            passphrase="secretpassphrase",
            dry_run=True,
        )

    overlay_mount_idx = next(
        i
        for i, cmd in enumerate(recorded_cmds)
        if cmd[:4] == ["mount", "-t", "overlay", "overlay"]
        and any("upperdir=/mnt/freeside-target/var/lib/freeside/mutable-etc" in arg for arg in cmd)
        and any("workdir=/mnt/freeside-target/var/lib/freeside/etc-work" in arg for arg in cmd)
    )
    sysusers_idx = next(i for i, cmd in enumerate(recorded_cmds) if "systemd-sysusers" in cmd)
    useradd_idx = next(i for i, cmd in enumerate(recorded_cmds) if "useradd" in cmd)

    assert not any("systemd-firstboot" in cmd for cmd in recorded_cmds)
    assert overlay_mount_idx < sysusers_idx
    assert overlay_mount_idx < useradd_idx

    umount_etc_idx = next(
        i for i, cmd in enumerate(recorded_cmds) if cmd == ["umount", "/mnt/freeside-target/etc"]
    )
    umount_var_idx = next(
        i for i, cmd in enumerate(recorded_cmds) if cmd == ["umount", "/mnt/freeside-target/var"]
    )
    umount_root_idx = next(
        i for i, cmd in enumerate(recorded_cmds) if cmd == ["umount", "/mnt/freeside-target"]
    )

    seal_idx = next(
        i
        for i, cmd in enumerate(recorded_cmds)
        if cmd == ["btrfs", "property", "set", "/mnt/freeside-target", "ro", "true"]
    )
    assert useradd_idx < seal_idx < umount_etc_idx
    assert umount_etc_idx < umount_var_idx < umount_root_idx

