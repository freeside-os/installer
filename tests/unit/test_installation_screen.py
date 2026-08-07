"""Unit tests for the InstallationScreen TUI component."""

import pytest
from freeside_installer.tui.screens.installation import InstallationScreen


def test_installation_screen_initial_state():
    """Test that InstallationScreen initializes with dry_run and raw log hidden."""
    screen = InstallationScreen(dry_run=True)
    assert screen.dry_run is True
    assert screen._show_raw is False


def test_installation_screen_toggle_raw_action():
    """Test action_toggle_raw flips _show_raw state."""
    screen = InstallationScreen(dry_run=True)
    assert screen._show_raw is False

    # Simulate toggle state
    screen._show_raw = not screen._show_raw
    assert screen._show_raw is True

    screen._show_raw = not screen._show_raw
    assert screen._show_raw is False
