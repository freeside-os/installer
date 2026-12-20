"""Network service: interface detection, connectivity checks, and configuration.

NetworkService handles Live ISO network operations: detecting physical
network interfaces via sysfs (/sys/class/net), checking default routes via
procfs (/proc/net/route), and configuring wired/wireless networking via
networkctl and iwctl.
"""

from __future__ import annotations

import ipaddress
import logging
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

from freeside_installer.services.runner import CommandRunner

logger = logging.getLogger(__name__)

_VIRTUAL_PREFIXES = ("docker", "br-", "veth", "virbr")


@dataclass
class NetworkInterface:
    """Represents a physical network interface."""

    name: str
    state: str  # "UP", "DOWN", "UNKNOWN", etc.
    mac: str = ""
    is_wireless: bool = False


class NetworkService:
    """Manages Live ISO network interface detection, connectivity checks, and setup."""

    def __init__(
        self,
        runner: CommandRunner,
        *,
        sys_net_root: Path = Path("/sys/class/net"),
        proc_route_path: Path = Path("/proc/net/route"),
        proc_ipv6_route_path: Path = Path("/proc/net/ipv6_route"),
        network_dir: Path = Path("/etc/systemd/network"),
    ) -> None:
        self._runner = runner
        self._sys_net_root = sys_net_root
        self._proc_route_path = proc_route_path
        self._proc_ipv6_route_path = proc_ipv6_route_path
        self._network_dir = network_dir

    def detect_interfaces(self) -> list[NetworkInterface]:
        """Enumerate physical network interfaces from /sys/class/net."""
        if not self._sys_net_root.is_dir():
            logger.warning("sysfs network directory not found: %s", self._sys_net_root)
            return []

        interfaces: list[NetworkInterface] = []
        for entry in sorted(self._sys_net_root.iterdir(), key=lambda p: p.name):
            name = entry.name
            if name == "lo" or name.startswith(_VIRTUAL_PREFIXES):
                continue

            state = self._read_sys_attr(entry / "operstate", default="UNKNOWN").upper()
            mac = self._read_sys_attr(entry / "address", default="")
            is_wireless = (
                (entry / "wireless").is_dir()
                or (entry / "phy80211").exists()
                or name.startswith("wl")
            )
            interfaces.append(
                NetworkInterface(
                    name=name,
                    state=state,
                    mac=mac,
                    is_wireless=is_wireless,
                )
            )

        logger.info("Detected %d physical network interfaces", len(interfaces))
        return interfaces

    @staticmethod
    def _read_sys_attr(path: Path, *, default: str = "") -> str:
        try:
            return path.read_text(encoding="utf-8").strip() or default
        except OSError:
            return default

    def has_connectivity(self) -> bool:
        """Check /proc/net/route (and ipv6_route) for an active default route."""
        return self._has_ipv4_default_route() or self._has_ipv6_default_route()

    def _has_ipv4_default_route(self) -> bool:
        try:
            content = self._proc_route_path.read_text(encoding="utf-8")
        except OSError:
            return False

        for line in content.splitlines()[1:]:
            cols = line.split()
            if len(cols) < 8:
                continue
            iface, dest, _gw, flags_hex, _ref, _use, _metric, mask = cols[:8]
            if iface == "lo":
                continue
            try:
                flags = int(flags_hex, 16)
            except ValueError:
                continue
            if dest == "00000000" and mask == "00000000" and (flags & 0x1) != 0:
                return True
        return False

    def _has_ipv6_default_route(self) -> bool:
        try:
            content = self._proc_ipv6_route_path.read_text(encoding="utf-8")
        except OSError:
            return False

        for line in content.splitlines():
            cols = line.split()
            if len(cols) < 10:
                continue
            dest, dest_prefix = cols[0], cols[1]
            flags_hex, iface = cols[8], cols[9]
            if iface == "lo":
                continue
            try:
                flags = int(flags_hex, 16)
            except ValueError:
                continue
            if dest == "0" * 32 and dest_prefix == "00" and (flags & 0x1) != 0:
                return True
        return False

    def wait_for_connectivity(self, *, timeout: int = 30, poll_interval: float = 2.0) -> bool:
        """Poll for an active default route. Returns True if connected."""
        deadline = time.monotonic() + timeout
        while True:
            if self.has_connectivity():
                logger.info("Network connectivity established")
                return True
            if time.monotonic() >= deadline:
                break
            time.sleep(min(poll_interval, max(0.0, deadline - time.monotonic())))
        logger.warning("Network connectivity not established within %ds", timeout)
        return False

    def scan_wifi(self, interface: str) -> str:
        """Trigger a Wi-Fi scan and return `iwctl station <iface> get-networks` output."""
        need_super = os.geteuid() != 0
        self._runner.run(
            ["iwctl", "station", interface, "scan"],
            superuser=need_super,
            check=False,
            capture=True,
        )
        result = self._runner.run(
            ["iwctl", "station", interface, "get-networks"],
            superuser=need_super,
            check=False,
            capture=True,
        )
        return result.stdout or ""

    def connect_wifi(self, interface: str, ssid: str, passphrase: str | None = None) -> bool:
        """Connect to a Wi-Fi network via iwctl."""
        need_super = os.geteuid() != 0
        cmd = ["iwctl"]
        if passphrase:
            cmd.extend(["--passphrase", passphrase])
        cmd.extend(["station", interface, "connect", ssid])
        result = self._runner.run(cmd, superuser=need_super, check=False)
        return result.returncode == 0

    def reconfigure_interface(self, interface: str) -> bool:
        """Reconfigure an interface via systemd-networkd (`networkctl reconfigure`)."""
        need_super = os.geteuid() != 0
        result = self._runner.run(
            ["networkctl", "reconfigure", interface],
            superuser=need_super,
            check=False,
        )
        return result.returncode == 0

    def configure_static_ip(
        self,
        interface: str,
        address_cidr: str,
        gateway: str,
        dns: str = "",
    ) -> Path:
        """Write /etc/systemd/network/90-static.network and reload systemd-networkd."""
        if not interface or interface.startswith("-") or not re.fullmatch(r"[A-Za-z0-9._:@-]+", interface):
            raise ValueError(f"Invalid network interface name: {interface!r}")
        if "/" not in address_cidr:
            raise ValueError(
                f"Invalid IP/prefix '{address_cidr}': expected CIDR notation (e.g. 192.168.1.50/24)"
            )
        ipaddress.ip_interface(address_cidr)
        ipaddress.ip_address(gateway)
        dns_servers = dns.replace(",", " ").split() if dns else []
        for server in dns_servers:
            ipaddress.ip_address(server)

        lines = [
            "[Match]",
            f"Name={interface}",
            "",
            "[Network]",
            f"Address={address_cidr}",
            f"Gateway={gateway}",
        ]
        for server in dns_servers:
            lines.append(f"DNS={server}")
        content = "\n".join(lines) + "\n"

        target = self._network_dir / "90-static.network"
        need_super = os.geteuid() != 0
        if not self._runner.dry_run and not need_super:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        else:
            self._runner.run(
                ["mkdir", "-p", str(target.parent)],
                superuser=need_super,
            )
            self._runner.run(
                ["tee", str(target)],
                superuser=need_super,
                stdin_data=content,
                capture=True,
            )

        self._runner.run(["networkctl", "reload"], superuser=need_super, check=False)
        self.reconfigure_interface(interface)
        return target
