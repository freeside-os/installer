"""Unit tests for the restructured CLI commands and WAL state tracker."""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import click
import pytest
from click.testing import CliRunner

from freeside_installer.cli import main
from freeside_installer.models import WizardResult
from freeside_installer.usecases.bootstrap import InstallStateTracker


def test_install_state_tracker_lifecycle(tmp_path: Path):
    state_file = tmp_path / "install-state.json"
    
    # 1. Start fresh
    tracker = InstallStateTracker(path=state_file)
    assert not tracker.is_step_completed("storage_setup")
    
    # 2. Mark completed and save
    tracker.mark_step_completed("storage_setup")
    assert tracker.is_step_completed("storage_setup")
    assert state_file.exists()
    
    # 3. Reload from file
    tracker2 = InstallStateTracker(path=state_file)
    assert tracker2.is_step_completed("storage_setup")
    assert not tracker2.is_step_completed("seeding")
    
    # 4. Clear
    tracker.clear()
    assert not state_file.exists()


@patch("freeside_installer.cli.assert_live_environment")
@patch("freeside_installer.plan_io.read_plan")
@patch("freeside_installer.usecases.bootstrap.execute_bootstrap")
def test_cli_apply_passphrase_env(mock_execute, mock_read, mock_guard, monkeypatch):
    runner = CliRunner()
    monkeypatch.setenv("LUKS_PASSPHRASE", "env_secret_passphrase")
    
    # Create a dummy plan file
    with runner.isolated_filesystem():
        plan_file = Path("plan.toml")
        plan_file.write_text("dummy plan")
        
        result = runner.invoke(main, ["apply", str(plan_file)])
        
        assert result.exit_code == 0
        mock_execute.assert_called_once()
        # Verify it passed the passphrase from the env var
        assert mock_execute.call_args[1]["passphrase"] == "env_secret_passphrase"


@patch("freeside_installer.cli.assert_live_environment")
@patch("freeside_installer.plan_io.read_plan")
@patch("freeside_installer.usecases.bootstrap.execute_bootstrap")
@patch("click.prompt")
def test_cli_apply_passphrase_prompt(mock_prompt, mock_execute, mock_read, mock_guard, monkeypatch):
    runner = CliRunner()
    monkeypatch.delenv("LUKS_PASSPHRASE", raising=False)
    mock_prompt.return_value = "prompted_passphrase"
    
    with runner.isolated_filesystem():
        plan_file = Path("plan.toml")
        plan_file.write_text("dummy plan")
        
        result = runner.invoke(main, ["apply", str(plan_file)])
        
        assert result.exit_code == 0
        mock_prompt.assert_called_once_with("LUKS passphrase", hide_input=True)
        mock_execute.assert_called_once()
        assert mock_execute.call_args[1]["passphrase"] == "prompted_passphrase"


@patch("freeside_installer.cli.assert_live_environment")
@patch("freeside_installer.plan_io.read_plan")
@patch("freeside_installer.usecases.bootstrap.execute_bootstrap")
def test_cli_apply_passphrase_file(mock_execute, mock_read, mock_guard, monkeypatch):
    runner = CliRunner()
    monkeypatch.delenv("LUKS_PASSPHRASE", raising=False)
    
    with runner.isolated_filesystem():
        plan_file = Path("plan.toml")
        plan_file.write_text("dummy plan")
        
        pass_file = Path("passphrase.txt")
        pass_file.write_text("file_passphrase\n")
        
        result = runner.invoke(main, ["apply", str(plan_file), "--passphrase-file", str(pass_file)])
        
        assert result.exit_code == 0
        mock_execute.assert_called_once()
        assert mock_execute.call_args[1]["passphrase"] == "file_passphrase"


@patch("freeside_installer.usecases.plan_wizard.run_wizard")
def test_cli_default_command_falls_back_to_install(mock_run_wizard, monkeypatch):
    runner = CliRunner()
    monkeypatch.setenv("LUKS_PASSPHRASE", "dummy")

    # Mocking wizard outputting a config and passphrase
    mock_run_wizard.return_value = WizardResult(plan=MagicMock(), passphrase="tui_passphrase")

    # Invoke main without subcommand
    result = runner.invoke(main, [])

    assert result.exit_code == 0
    # Verifies that run_wizard was called, which is inside the "install" subcommand flow
    mock_run_wizard.assert_called_once_with(plan_only=False, dry_run=False)


@patch("freeside_installer.usecases.plan_wizard.run_wizard")
@patch("freeside_installer.plan_io.write_plan")
def test_cli_plan_subcommand_uses_plan_only(mock_write, mock_run_wizard):
    runner = CliRunner()
    mock_run_wizard.return_value = WizardResult(plan=MagicMock(), passphrase="")
    
    with runner.isolated_filesystem():
        result = runner.invoke(main, ["plan", "-o", "my_plan.toml"])
        
        assert result.exit_code == 0
        mock_run_wizard.assert_called_once_with(plan_only=True)
        mock_write.assert_called_once()
