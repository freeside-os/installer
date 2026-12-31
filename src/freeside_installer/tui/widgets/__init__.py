"""Reusable Rich renderables and TUI widgets for the Freeside installer."""

from __future__ import annotations

import math
import os
import sys
from collections.abc import Mapping

import tomli_w
from rich import box
from rich.console import Group
from rich.panel import Panel
from rich.style import Style
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text
from textual.widgets import Static

from freeside_installer.models import FreesideInstallation
from freeside_installer.plan_io import _plan_to_dict

# Brand palette tokens (docs/reference/visual_identity.md)
_SURFACE = "#101522"
_SURFACE_ALT = "#0c101b"
_BORDER_STRONG = "#2c3a56"
_TEXT = "#e8ecf4"
_TEXT_STRONG = "#f5f8ff"
_TEXT_MUTED = "#98a6bd"
_CYAN = "#47e5ff"
_VIOLET = "#9b72ff"
_MAGENTA = "#f042d4"
_GREEN = "#4ade80"

# Symmetric capsule geometry matching docs/assets/logo.svg (64×64 viewBox),
# rasterized into a 6×3 Unicode Braille grid (12×12 dots, exact 180° symmetry).
_SPINDLE_SEGMENTS = (
    ((14.0, 42.0), (22.0, 50.0), 3.0),
    ((19.5, 29.5), (34.5, 44.5), 3.15),
    ((29.5, 19.5), (44.5, 34.5), 3.15),
    ((42.0, 14.0), (50.0, 22.0), 3.0),
)
_SPINDLE_COLS = 6
_SPINDLE_ROWS = 3
_SPINDLE_PAD = 9.5
_SPINDLE_RAD_SCALE = 0.95
_BRAILLE_BITS = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)

_GRADIENT_STOPS = (
    (0x47, 0xE5, 0xFF),  # #47e5ff (cyan)
    (0x9B, 0x72, 0xFF),  # #9b72ff (violet)
    (0xF0, 0x42, 0xD4),  # #f042d4 (magenta-bright)
)


def _brand_gradient_rgb(t: float) -> tuple[float, float, float]:
    """Interpolate an RGB color along the cyan → violet → magenta brand gradient."""
    t = max(0.0, min(1.0, t))
    if t < 0.5:
        u = t * 2.0
        a, b = _GRADIENT_STOPS[0], _GRADIENT_STOPS[1]
    else:
        u = (t - 0.5) * 2.0
        a, b = _GRADIENT_STOPS[1], _GRADIENT_STOPS[2]
    return (
        a[0] + (b[0] - a[0]) * u,
        a[1] + (b[1] - a[1]) * u,
        a[2] + (b[2] - a[2]) * u,
    )


def _brand_gradient_hex(t: float) -> str:
    """Interpolate a hex color along the cyan → violet → magenta brand gradient."""
    r, g, bl = _brand_gradient_rgb(t)
    return f"#{round(r):02x}{round(g):02x}{round(bl):02x}"


def _spindle_gradient_rgb(x: float, y: float) -> tuple[float, float, float]:
    """Project (x, y) in SVG viewBox space onto the (12, 52) → (52, 12) gradient."""
    dx, dy = 40.0, -40.0
    t = ((x - 12.0) * dx + (y - 52.0) * dy) / (dx * dx + dy * dy)
    return _brand_gradient_rgb(t)


def _dist_to_segment(
    px: float,
    py: float,
    a: tuple[float, float],
    b: tuple[float, float],
) -> float:
    vx, vy = b[0] - a[0], b[1] - a[1]
    wx, wy = px - a[0], py - a[1]
    c1 = wx * vx + wy * vy
    if c1 <= 0.0:
        return math.hypot(px - a[0], py - a[1])
    c2 = vx * vx + vy * vy
    if c2 <= c1:
        return math.hypot(px - b[0], py - b[1])
    t = c1 / c2
    return math.hypot(px - (a[0] + t * vx), py - (a[1] + t * vy))


def render_brand_icon(bg: str = _SURFACE) -> Text:
    """Render the Freeside Sliced Monolith Spindle icon as a 6×3 Braille dot matrix."""
    span = 64.0 - 2.0 * _SPINDLE_PAD
    dot_w = _SPINDLE_COLS * 2
    dot_h = _SPINDLE_ROWS * 4
    icon = Text()
    for cr in range(_SPINDLE_ROWS):
        for cc in range(_SPINDLE_COLS):
            bits = 0
            acc_r = acc_g = acc_b = 0.0
            count = 0
            for dr in range(4):
                for dc in range(2):
                    x = _SPINDLE_PAD + (cc * 2 + dc + 0.5) / dot_w * span
                    y = _SPINDLE_PAD + (cr * 4 + dr + 0.5) / dot_h * span
                    if any(
                        _dist_to_segment(x, y, a, b) <= rad * _SPINDLE_RAD_SCALE
                        for a, b, rad in _SPINDLE_SEGMENTS
                    ):
                        bits |= _BRAILLE_BITS[dr][dc]
                        r, g, bl = _spindle_gradient_rgb(x, y)
                        acc_r += r
                        acc_g += g
                        acc_b += bl
                        count += 1
            if count:
                fg = f"#{round(acc_r / count):02x}{round(acc_g / count):02x}{round(acc_b / count):02x}"
                icon.append(chr(0x2800 + bits), style=Style(color=fg, bgcolor=bg))
            else:
                icon.append(" ", style=Style(bgcolor=bg))
        if cr + 1 < _SPINDLE_ROWS:
            icon.append("\n")
    return icon


_NO_BRAILLE_TERMS = frozenset({"", "dumb", "linux", "vt100", "vt102", "vt220", "cons25"})


def supports_braille_logo(
    *,
    env: Mapping[str, str] | None = None,
    encoding: str | None = None,
) -> bool:
    """Return True when the active terminal is expected to render Unicode Braille."""
    environ = os.environ if env is None else env
    term = environ.get("TERM", "").strip().lower()
    if term in _NO_BRAILLE_TERMS:
        return False

    enc = sys.stdout.encoding if encoding is None else encoding
    if enc:
        try:
            "\u2801".encode(enc)
        except (UnicodeEncodeError, LookupError):
            return False
    return True


def render_step_banner(
    title: str,
    subtitle: str,
    *,
    step: int | None = None,
    total: int | None = None,
    badge: str = "",
    show_logo: bool | None = None,
) -> Panel:
    """Render a consistent Rich header banner with optional spindle icon and step progress."""
    include_logo = supports_braille_logo() if show_logo is None else show_logo
    grid = Table.grid(expand=True, padding=(0, 2))
    if include_logo:
        grid.add_column(width=_SPINDLE_COLS, no_wrap=True)
    grid.add_column(ratio=1, vertical="middle")
    grid.add_column(justify="right", vertical="middle")

    left = Text()
    left.append(title.upper(), style=f"bold {_TEXT_STRONG}")
    if subtitle:
        left.append(f"\n{subtitle}", style=_TEXT_MUTED)

    right = Text()
    if step is not None and total is not None and total > 0:
        for idx in range(1, total + 1):
            if idx <= step:
                t = (idx - 1) / (total - 1) if total > 1 else 0.0
                right.append("●", style=f"bold {_brand_gradient_hex(t)}")
            else:
                right.append("○", style=_BORDER_STRONG)
            if idx < total:
                right.append(" ")
        right.append(f"  Step {step}/{total}", style=f"bold {_CYAN}")
    elif badge:
        right.append(f"[{badge}]", style=f"bold {_MAGENTA}")

    if include_logo:
        grid.add_row(render_brand_icon(bg=_SURFACE), left, right)
    else:
        grid.add_row(left, right)
    return Panel(
        grid,
        box=box.ROUNDED,
        border_style=_BORDER_STRONG,
        padding=(0, 2),
        style=f"on {_SURFACE}",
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
    grid.add_column(style=f"bold {_TEXT_MUTED}")
    grid.add_column()

    efi_text = Text(f"✓ {efi}", style=f"bold {_GREEN}") if efi else Text("○ Not selected", style=_TEXT_MUTED)
    root_text = Text(f"✓ {root}", style=f"bold {_GREEN}") if root else Text("○ Not selected", style=_TEXT_MUTED)

    grid.add_row("EFI Partition:", efi_text)
    grid.add_row("Root Partition:", root_text)
    return grid


def render_plan_summary(plan: FreesideInstallation) -> Group:
    """Render a structured Rich summary table of the deployment plan."""
    table = Table(box=box.SIMPLE_HEAVY, expand=True, show_header=True, header_style=f"bold {_VIOLET}")
    table.add_column("Section", style=f"bold {_TEXT_MUTED}", width=18)
    table.add_column("Setting", style=_TEXT_MUTED, width=22)
    table.add_column("Value", style=_TEXT)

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
        style=f"italic {_TEXT_MUTED}",
    )
    return Group(table, Text(""), note)


def render_plan_toml_syntax(plan: FreesideInstallation) -> Syntax:
    """Render the deployment plan as syntax-highlighted TOML with masked password hash."""
    plan_dict = _plan_to_dict(plan)
    toml_str = tomli_w.dumps(plan_dict)
    if plan.user.password_hash:
        toml_str = toml_str.replace(plan.user.password_hash, "<SHA-512 hash hidden>")
    return Syntax(toml_str, "toml", theme="monokai", background_color=_SURFACE_ALT)


def render_interface_table(interfaces: list) -> Table:
    """Render detected network interfaces as a Rich table."""
    table = Table(box=box.SIMPLE_HEAVY, expand=True, show_header=True, header_style=f"bold {_VIOLET}")
    table.add_column("Interface", style=f"bold {_TEXT}")
    table.add_column("State")
    table.add_column("Type", style=_TEXT_MUTED)
    table.add_column("MAC Address", style=_TEXT_MUTED)

    if not interfaces:
        table.add_row("—", Text("No interfaces detected", style=_TEXT_MUTED), "—", "—")
        return table

    for iface in interfaces:
        state_style = f"bold {_GREEN}" if iface.state == "UP" else _TEXT_MUTED
        iface_type = "Wireless" if iface.is_wireless else "Wired"
        table.add_row(
            iface.name,
            Text(iface.state, style=state_style),
            iface_type,
            iface.mac or "—",
        )
    return table
