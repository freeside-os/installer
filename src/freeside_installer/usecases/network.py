"""Stage 1 Live ISO interactive network setup.

Guides the user on a Live ISO TTY through connecting to Wi-Fi (iwctl),
retrying wired DHCP (networkctl), or configuring a static IP
(/etc/systemd/network/90-static.network) so credentials/configs can be
carried over to the installed system during Stage 1 provisioning.
"""

from __future__ import annotations

import logging
import sys

import click

from freeside_installer.guards import assert_live_environment
from freeside_installer.services.network import NetworkInterface, NetworkService
from freeside_installer.services.runner import CommandRunner

logger = logging.getLogger(__name__)


def _choose_interface(
    interfaces: list[NetworkInterface],
    prompt_label: str,
) -> NetworkInterface | None:
    """Select an interface from a list, prompting if multiple are present."""
    if not interfaces:
        return None
    if len(interfaces) == 1:
        return interfaces[0]

    for idx, iface in enumerate(interfaces, start=1):
        kind = "Wi-Fi" if iface.is_wireless else "Wired"
        click.echo(f"  {idx}) {iface.name} ({kind}, {iface.state})")
    choice = click.prompt(prompt_label, type=click.IntRange(1, len(interfaces)), default=1)
    return interfaces[choice - 1]


def _print_interfaces(interfaces: list[NetworkInterface]) -> None:
    if not interfaces:
        click.echo("  (no physical network interfaces detected)")
        return
    for iface in interfaces:
        kind = "Wi-Fi" if iface.is_wireless else "Wired"
        mac = iface.mac or "unknown"
        click.echo(f"  - {iface.name:<12} {kind:<6} state={iface.state:<8} mac={mac}")


def interactive_network_setup(
    network: NetworkService,
    interfaces: list[NetworkInterface],
) -> bool:
    """Guide the user on a TTY to establish network connectivity. Returns True if online."""
    click.echo("\n[*] Live ISO network setup (configured Wi-Fi/static profiles carry over to the installed system).")
    click.echo("Detected network interfaces:")
    _print_interfaces(interfaces)

    while not network.has_connectivity():
        wireless = [i for i in interfaces if i.is_wireless]
        wired = [i for i in interfaces if not i.is_wireless]

        click.echo("\nSelect an option:")
        click.echo("  1) Connect to Wi-Fi (iwctl)")
        click.echo("  2) Retry wired DHCP (networkctl reconfigure)")
        click.echo("  3) Configure static IP (/etc/systemd/network/90-static.network)")
        click.echo("  4) Re-check connectivity")
        click.echo("  5) Skip for now")

        choice = click.prompt("Choice", type=click.IntRange(1, 5), default=1 if wireless else 2)

        if choice == 1:
            iface = _choose_interface(wireless or interfaces, "Select wireless interface")
            if iface is None:
                click.echo("[-] No network interfaces available.")
                continue
            click.echo(f"[*] Scanning Wi-Fi networks on {iface.name}...")
            networks_output = network.scan_wifi(iface.name)
            if networks_output.strip():
                click.echo(networks_output.rstrip())
            ssid = click.prompt("SSID").strip()
            if not ssid:
                continue
            passphrase = click.prompt(
                "Passphrase (leave empty for open network)",
                default="",
                hide_input=True,
                show_default=False,
            )
            network.connect_wifi(iface.name, ssid, passphrase or None)
            if network.wait_for_connectivity(timeout=15):
                return True
            click.echo("[-] Still offline after Wi-Fi connect attempt.")

        elif choice == 2:
            iface = _choose_interface(wired or interfaces, "Select wired interface")
            if iface is None:
                click.echo("[-] No network interfaces available.")
                continue
            click.echo(f"[*] Reconfiguring {iface.name} via networkctl...")
            network.reconfigure_interface(iface.name)
            if network.wait_for_connectivity(timeout=15):
                return True
            click.echo("[-] Still offline after DHCP retry.")

        elif choice == 3:
            iface = _choose_interface(interfaces, "Select interface")
            if iface is None:
                click.echo("[-] No network interfaces available.")
                continue
            address = click.prompt("IPv4 address with prefix (e.g. 192.168.1.50/24)").strip()
            gateway = click.prompt("Gateway IPv4 address (e.g. 192.168.1.1)").strip()
            dns = click.prompt("DNS server(s) (space-separated, optional)", default="").strip()
            try:
                target = network.configure_static_ip(iface.name, address, gateway, dns)
            except ValueError as exc:
                click.echo(f"[-] Invalid network configuration: {exc}")
                continue
            click.echo(f"[*] Wrote {target} and reloaded systemd-networkd.")
            if network.wait_for_connectivity(timeout=10):
                return True
            click.echo("[-] Still offline after static IP configuration.")

        elif choice == 4:
            interfaces = network.detect_interfaces()
            _print_interfaces(interfaces)
            if network.has_connectivity():
                return True
            click.echo("[-] Still offline.")

        elif choice == 5:
            return False

    return True


def execute_network_setup(*, dry_run: bool = False) -> bool:
    """Run Live ISO network setup interactively if on a TTY. Returns True if online."""
    assert_live_environment()

    runner = CommandRunner(dry_run=dry_run)
    network = NetworkService(runner)
    interfaces = network.detect_interfaces()
    logger.info(
        "Detected %d network interface(s): %s",
        len(interfaces),
        [i.name for i in interfaces],
    )

    if network.has_connectivity():
        click.echo("[+] Network connectivity is already active.")
        return True

    if not sys.stdin.isatty():
        logger.info("Non-interactive session; skipping interactive network setup.")
        return False

    return interactive_network_setup(network, interfaces)
