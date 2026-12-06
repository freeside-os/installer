"""Reusable Rich renderables and TUI widgets for the Freeside installer."""

from __future__ import annotations

import tomli_w
from rich import box
from rich.console import Group
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text
from textual.widgets import Static

from freeside_installer.models import FreesideInstallation
from freeside_installer.plan_io import _plan_to_dict


def render_step_banner(
    title: str,
    subtitle: str,
    *,
    step: int | None = None,
    total: int | None = None,
    badge: str = "",
) -> Panel:
    """Render a consistent Rich header banner with step-dot progress or a stage badge."""
    grid = Table.grid(expand=True)
    grid.add_column(ratio=1)
    grid.add_column(justify="right")

    left = Text()
    left.append(title.upper(), style="bold #00e5a0")
    if subtitle:
        left.append(f"\n{subtitle}", style="#9fb3c8")

    right = Text()
    if step is not None and total is not None and total > 0:
        for idx in range(1, total + 1):
            if idx <= step:
                right.append("●", style="bold #00e5a0")
            else:
                right.append("○", style="#4b6175")
            if idx < total:
                right.append(" ")
        right.append(f"  Step {step}/{total}", style="bold #38bdf8")
    elif badge:
        right.append(f"[{badge}]", style="bold #38bdf8")

    grid.add_row(left, right)
    return Panel(
        grid,
        box=box.ROUNDED,
        border_style="#00e5a0",
        padding=(0, 2),
        style="on #11181f",
    )


class StepHeader(Static):
    """Unified Rich step banner widget."""

    DEFAULT_CSS = """
    StepHeader {
        margin-bottom: 1;
        height: auto;
    }
    """

    def __init__(
        self,
        title: str,
        subtitle: str = "",
        *,
        step: int | None = None,
        total: int | None = None,
        badge: str = "",
        **kwargs,
    ) -> None:
        super().__init__(
            render_step_banner(title, subtitle, step=step, total=total, badge=badge),
            **kwargs,
        )


def render_partition_status(efi: str, root: str) -> Table:
    """Render selected EFI and root partitions as a Rich grid."""
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="bold #9fb3c8")
    grid.add_column()

    efi_text = Text(f"✓ {efi}", style="bold #34d399") if efi else Text("○ Not selected", style="#7b93a8")
    root_text = Text(f"✓ {root}", style="bold #34d399") if root else Text("○ Not selected", style="#7b93a8")

    grid.add_row("EFI Partition:", efi_text)
    grid.add_row("Root Partition:", root_text)
    return grid


def render_plan_summary(plan: FreesideInstallation) -> Group:
    """Render a structured Rich summary table of the deployment plan."""
    table = Table(box=box.SIMPLE_HEAVY, expand=True, show_header=True, header_style="bold #38bdf8")
    table.add_column("Section", style="bold #9fb3c8", width=18)
    table.add_column("Setting", style="#9fb3c8", width=22)
    table.add_column("Value", style="#e2ecf5")

    home_layout = (
        plan.storage.dedicated_home_partition
        if plan.storage.dedicated_home_partition
        else ("Btrfs @home subvolume" if plan.storage.create_btrfs_home_subvolume else "Not configured")
    )
    table.add_row("Storage", "EFI Partition", plan.storage.efi_partition or "—")
    table.add_row("", "Format ESP", "Yes (mkfs.vfat)" if plan.storage.format_efi else "No (reuse existing)")
    table.add_row("", "Root Partition", plan.storage.root_partition or "—")
    table.add_row("", "Home Layout", home_layout)

    tpm_text = "Enabled (auto-unlock)" if plan.crypto.tpm2_enroll else "Disabled (passphrase only)"
    table.add_row("Encryption", "LUKS2 Root", "Enabled")
    table.add_row("", "TPM2 Enrollment", tpm_text)

    pw_display = "<SHA-512 hash hidden>" if plan.user.password_hash else "Not set"
    table.add_row("Profile & User", "Target Profile", plan.identity.profile)
    table.add_row("", "Admin User", plan.user.username or "—")
    table.add_row("", "Home Directory", plan.user.home_dir or "—")
    table.add_row("", "Login Shell", plan.user.shell or "—")
    table.add_row("", "Password Hash", pw_display)

    note = Text(
        "Note: Hostname, locale, keymap, timezone, and machine-id will be configured "
        "on first boot via systemd-firstboot.",
        style="italic #7b93a8",
    )
    return Group(table, Text(""), note)


def render_plan_toml_syntax(plan: FreesideInstallation) -> Syntax:
    """Render the deployment plan as syntax-highlighted TOML with masked password hash."""
    plan_dict = _plan_to_dict(plan)
    toml_str = tomli_w.dumps(plan_dict)
    if plan.user.password_hash:
        toml_str = toml_str.replace(plan.user.password_hash, "<SHA-512 hash hidden>")
    return Syntax(toml_str, "toml", theme="monokai", background_color="#080c10")


def render_interface_table(interfaces: list) -> Table:
    """Render detected network interfaces as a Rich table."""
    table = Table(box=box.SIMPLE_HEAVY, expand=True, show_header=True, header_style="bold #38bdf8")
    table.add_column("Interface", style="bold #e2ecf5")
    table.add_column("State")
    table.add_column("Type", style="#9fb3c8")
    table.add_column("MAC Address", style="#7b93a8")

    if not interfaces:
        table.add_row("—", Text("No interfaces detected", style="#7b93a8"), "—", "—")
        return table

    for iface in interfaces:
        state_style = "bold #34d399" if iface.state == "UP" else "#7b93a8"
        iface_type = "Wireless" if iface.is_wireless else "Wired"
        table.add_row(
            iface.name,
            Text(iface.state, style=state_style),
            iface_type,
            iface.mac or "—",
        )
    return table
