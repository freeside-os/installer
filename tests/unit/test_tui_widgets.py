"""Unit tests for Rich TUI renderables and Textual screen smoke tests."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import patch

from rich.console import Console
from textual.widgets import Button, Static

from freeside_installer.models import (
    CryptoConfig,
    FreesideInstallation,
    IdentityConfig,
    StorageConfig,
    UserConfig,
)
from freeside_installer.tui.app import FreesideInstallerApp
from freeside_installer.tui.screens.identity import IdentityScreen
from freeside_installer.tui.screens.partitions import PartitionsScreen
from freeside_installer.tui.widgets import (
    render_interface_table,
    render_partition_status,
    render_plan_summary,
    render_plan_toml_syntax,
    render_step_banner,
)


def _render_to_text(renderable) -> str:
    console = Console(record=True, width=90)
    console.print(renderable)
    return console.export_text()


def _sample_plan() -> FreesideInstallation:
    return FreesideInstallation(
        storage=StorageConfig(
            efi_partition="/dev/nvme0n1p1",
            root_partition="/dev/nvme0n1p2",
            format_efi=True,
            create_btrfs_home_subvolume=True,
        ),
        crypto=CryptoConfig(tpm2_enroll=True),
        identity=IdentityConfig(profile="desktop"),
        user=UserConfig(
            username="case",
            password_hash="$6$rounds=656000$secretsalt$secrethash",
            home_dir="/home/case",
            shell="/bin/fish",
        ),
    )


def test_render_step_banner_with_steps():
    text = _render_to_text(render_step_banner("Partition Strategy", "Pick disks", step=2, total=4))
    assert "PARTITION STRATEGY" in text
    assert "Pick disks" in text
    assert "Step 2/4" in text


def test_render_step_banner_with_badge():
    text = _render_to_text(render_step_banner("Stage 1", "Deploying", badge="EXECUTING"))
    assert "STAGE 1" in text
    assert "[EXECUTING]" in text


def test_render_partition_status():
    unselected = _render_to_text(render_partition_status("", ""))
    assert "Not selected" in unselected

    selected = _render_to_text(render_partition_status("/dev/sda1", "/dev/sda2"))
    assert "/dev/sda1" in selected
    assert "/dev/sda2" in selected


def test_render_plan_summary_masks_password_hash():
    plan = _sample_plan()
    text = _render_to_text(render_plan_summary(plan))
    assert "/dev/nvme0n1p1" in text
    assert "/dev/nvme0n1p2" in text
    assert "case" in text
    assert "desktop" in text
    assert "<SHA-512 hash hidden>" in text
    assert "secretsalt" not in text
    assert "secrethash" not in text


def test_render_plan_toml_syntax_masks_password_hash():
    plan = _sample_plan()
    text = _render_to_text(render_plan_toml_syntax(plan))
    assert 'username = "case"' in text
    assert "<SHA-512 hash hidden>" in text
    assert "secretsalt" not in text
    assert "secrethash" not in text


def test_render_interface_table():
    empty_text = _render_to_text(render_interface_table([]))
    assert "No interfaces detected" in empty_text

    ifaces = [
        SimpleNamespace(name="eth0", state="UP", is_wireless=False, mac="00:11:22:33:44:55"),
        SimpleNamespace(name="wlan0", state="DOWN", is_wireless=True, mac="aa:bb:cc:dd:ee:ff"),
    ]
    text = _render_to_text(render_interface_table(ifaces))
    assert "eth0" in text
    assert "Wired" in text
    assert "wlan0" in text
    assert "Wireless" in text


def test_app_mounts_partitions_and_validates_empty_selection():
    async def _run() -> None:
        app = FreesideInstallerApp(mode="wizard", plan_only=False, dry_run=True)
        with patch(
            "freeside_installer.tui.screens.partitions.enumerate_block_devices",
            return_value=[],
        ):
            async with app.run_test() as pilot:
                assert isinstance(app.screen, PartitionsScreen)
                hint = str(app.screen.query_one("#partition-hint", Static).render())
                assert "[E]" in hint
                assert "[R]" in hint
                assert "[C]" in hint
                cfdisk_label = str(app.screen.query_one("#btn-cfdisk", Button).label)
                assert "[C]" in cfdisk_label
                await pilot.click("#btn-next")
                err = str(app.screen.query_one("#error-label", Static).render())
                assert "EFI partition" in err

    asyncio.run(_run())


def test_identity_screen_validates_passphrase_and_user():
    async def _run() -> None:
        app = FreesideInstallerApp(mode="wizard", plan_only=False, dry_run=True)
        with patch(
            "freeside_installer.tui.screens.partitions.enumerate_block_devices",
            return_value=[],
        ):
            async with app.run_test() as pilot:
                await app.push_screen(IdentityScreen())
                await pilot.pause()
                assert isinstance(app.screen, IdentityScreen)
                await pilot.click("#btn-next")
                err = str(app.screen.query_one("#error-label", Static).render())
                assert "passphrase" in err.lower()

    asyncio.run(_run())
