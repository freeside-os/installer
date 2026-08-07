"""Unit tests for execute_bootstrap progress and output callbacks."""

import pytest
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
        identity=IdentityConfig(hostname="test-host", profile="desktop"),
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
