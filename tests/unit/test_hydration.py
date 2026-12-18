"""Unit tests for Stage 2 HydrationService and execute_hydrate."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from freeside_installer.models import FreesideInstallation, IdentityConfig
from freeside_installer.services.hydration import HydrationService
from freeside_installer.services.runner import CommandRunner
from freeside_installer.usecases.hydrate import execute_hydrate


def test_hydration_service_runs_straylight_sync_without_profile_or_disable():
    runner = CommandRunner(dry_run=True)
    hydration = HydrationService(runner)

    assert not hasattr(hydration, "disable_hydration_service")

    hydration.run_straylight_sync()
    assert len(runner.history) == 1
    assert runner.history[0][-2:] == ["straylight", "sync"]
    assert "--profile" not in runner.history[0]


@patch("freeside_installer.usecases.hydrate.assert_installed_environment")
@patch("freeside_installer.usecases.hydrate.read_plan")
@patch("freeside_installer.usecases.hydrate.HydrationService")
def test_execute_hydrate_runs_sync_only(mock_cls, mock_read_plan, mock_guard):
    mock_read_plan.return_value = FreesideInstallation(
        identity=IdentityConfig(profile="dev")
    )
    instance = MagicMock()
    instance.detect_interfaces.return_value = []
    instance.wait_for_connectivity.return_value = True
    mock_cls.return_value = instance

    execute_hydrate(dry_run=True)

    mock_guard.assert_called_once()
    instance.wait_for_connectivity.assert_called_once_with(timeout=60)
    instance.run_straylight_sync.assert_called_once_with()
