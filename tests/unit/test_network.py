"""Unit tests for Stage 1 NetworkService, execute_network_setup, and network CLI."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from freeside_installer.cli import main
from freeside_installer.services.network import NetworkInterface, NetworkService
from freeside_installer.services.runner import CommandRunner
from freeside_installer.usecases.network import execute_network_setup


def _make_iface(
    sys_net: Path,
    name: str,
    *,
    state: str = "up",
    mac: str = "aa:bb:cc:dd:ee:ff",
    wireless: bool = False,
) -> None:
    d = sys_net / name
    d.mkdir(parents=True)
    (d / "operstate").write_text(f"{state}\n", encoding="utf-8")
    (d / "address").write_text(f"{mac}\n", encoding="utf-8")
    if wireless:
        (d / "wireless").mkdir()


def test_detect_interfaces_reads_sysfs_and_filters_virtual(tmp_path: Path):
    sys_net = tmp_path / "sys_net"
    _make_iface(sys_net, "lo", state="unknown", mac="00:00:00:00:00:00")
    _make_iface(sys_net, "docker0", state="down")
    _make_iface(sys_net, "veth123", state="up")
    _make_iface(sys_net, "eth0", state="up", mac="52:54:00:12:34:56")
    _make_iface(sys_net, "wlan0", state="down", mac="00:11:22:33:44:55", wireless=True)

    network = NetworkService(CommandRunner(dry_run=True), sys_net_root=sys_net)
    ifaces = network.detect_interfaces()

    assert ifaces == [
        NetworkInterface(name="eth0", state="UP", mac="52:54:00:12:34:56", is_wireless=False),
        NetworkInterface(name="wlan0", state="DOWN", mac="00:11:22:33:44:55", is_wireless=True),
    ]


def test_has_connectivity_reads_proc_net_route(tmp_path: Path):
    route_v4 = tmp_path / "route"
    route_v6 = tmp_path / "ipv6_route"
    network = NetworkService(
        CommandRunner(dry_run=True),
        proc_route_path=route_v4,
        proc_ipv6_route_path=route_v6,
    )

    assert network.has_connectivity() is False

    route_v4.write_text(
        "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n"
        "eth0\t0002000A\t00000000\t0001\t0\t0\t100\t00FFFFFF\t0\t0\t0\n",
        encoding="utf-8",
    )
    assert network.has_connectivity() is False

    route_v4.write_text(
        "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n"
        "eth0\t00000000\t0202000A\t0003\t0\t0\t100\t00000000\t0\t0\t0\n",
        encoding="utf-8",
    )
    assert network.has_connectivity() is True

    route_v4.write_text(
        "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n",
        encoding="utf-8",
    )
    route_v6.write_text(
        "00000000000000000000000000000000 00 00000000000000000000000000000000 00 "
        "fe800000000000000000000000000001 00000064 00000000 00000000 00000003 eth0\n",
        encoding="utf-8",
    )
    assert network.has_connectivity() is True


def test_configure_static_ip_writes_unit_and_reloads(tmp_path: Path):
    network_dir = tmp_path / "network"
    runner = CommandRunner(dry_run=True)
    network = NetworkService(runner, network_dir=network_dir)

    target = network.configure_static_ip("eth0", "192.168.1.50/24", "192.168.1.1", "1.1.1.1 8.8.8.8")

    assert target == network_dir / "90-static.network"
    assert any(cmd[-2:] == ["networkctl", "reload"] for cmd in runner.history)
    assert any(cmd[-3:] == ["networkctl", "reconfigure", "eth0"] for cmd in runner.history)


def test_configure_static_ip_rejects_invalid_inputs(tmp_path: Path):
    runner = CommandRunner(dry_run=True)
    network = NetworkService(runner, network_dir=tmp_path / "network")

    with pytest.raises(ValueError, match="CIDR"):
        network.configure_static_ip("eth0", "192.168.1.50", "192.168.1.1")

    with pytest.raises(ValueError):
        network.configure_static_ip("eth0", "not-an-ip/24", "192.168.1.1")

    with pytest.raises(ValueError):
        network.configure_static_ip("eth0", "192.168.1.50/24", "bad-gw")

    with pytest.raises(ValueError):
        network.configure_static_ip("eth0", "192.168.1.50/24", "192.168.1.1", "bad-dns")

    for bad_iface in ("", "-eth0", "eth0\n[Network]", "eth0;rm"):
        with pytest.raises(ValueError, match="interface"):
            network.configure_static_ip(bad_iface, "192.168.1.50/24", "192.168.1.1")

    assert runner.history == []


def test_wifi_commands_use_iwctl():
    runner = CommandRunner(dry_run=True)
    network = NetworkService(runner)

    network.scan_wifi("wlan0")
    network.connect_wifi("wlan0", "FreesideNet", "secret123")

    assert any(cmd[-4:] == ["iwctl", "station", "wlan0", "scan"] for cmd in runner.history)
    assert any(cmd[-4:] == ["iwctl", "station", "wlan0", "get-networks"] for cmd in runner.history)
    assert any(
        cmd[-7:] == ["iwctl", "--passphrase", "secret123", "station", "wlan0", "connect", "FreesideNet"]
        for cmd in runner.history
    )


@patch("freeside_installer.usecases.network.assert_live_environment")
@patch("freeside_installer.usecases.network.NetworkService")
def test_execute_network_setup_already_online(mock_cls, mock_guard):
    instance = MagicMock()
    instance.detect_interfaces.return_value = [NetworkInterface(name="eth0", state="UP")]
    instance.has_connectivity.return_value = True
    mock_cls.return_value = instance

    assert execute_network_setup(dry_run=True) is True
    mock_guard.assert_called_once()


@patch("freeside_installer.usecases.network.click.prompt", side_effect=[5])
@patch("freeside_installer.usecases.network.sys.stdin")
@patch("freeside_installer.usecases.network.assert_live_environment")
@patch("freeside_installer.usecases.network.NetworkService")
def test_execute_network_setup_offline_skip(mock_cls, mock_guard, mock_stdin, _mock_prompt):
    mock_stdin.isatty.return_value = True
    instance = MagicMock()
    instance.detect_interfaces.return_value = [NetworkInterface(name="eth0", state="DOWN")]
    instance.has_connectivity.return_value = False
    mock_cls.return_value = instance

    assert execute_network_setup(dry_run=True) is False


@patch("freeside_installer.usecases.network.click.prompt", side_effect=[2])
@patch("freeside_installer.usecases.network.sys.stdin")
@patch("freeside_installer.usecases.network.assert_live_environment")
@patch("freeside_installer.usecases.network.NetworkService")
def test_execute_network_setup_wired_retry_succeeds(mock_cls, mock_guard, mock_stdin, _mock_prompt):
    mock_stdin.isatty.return_value = True
    instance = MagicMock()
    instance.detect_interfaces.return_value = [NetworkInterface(name="eth0", state="DOWN")]
    instance.has_connectivity.return_value = False
    instance.wait_for_connectivity.return_value = True
    mock_cls.return_value = instance

    assert execute_network_setup(dry_run=True) is True
    instance.reconfigure_interface.assert_called_once_with("eth0")
    instance.wait_for_connectivity.assert_called_once_with(timeout=15)


@patch("freeside_installer.cli.assert_live_environment")
@patch("freeside_installer.usecases.network.execute_network_setup")
def test_cli_network_command(mock_net, mock_guard):
    runner = CliRunner()
    res = runner.invoke(main, ["network"])

    assert res.exit_code == 0
    mock_guard.assert_called_once()
    mock_net.assert_called_once_with()
