"""Freeside Installer Textual App shell."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.widgets import Header, Footer

from freeside_installer.models import FreesideInstallation, WizardResult
from freeside_installer.tui.theme import CYBERDECK_CSS


class FreesideInstallerApp(App):
    """Main Textual application for the Freeside installer.

    Supports two modes:
      - mode="wizard": Interactive 5-screen installation wizard.
      - mode="hydration": Jump directly to the Stage 2 hydration screen.
    """

    CSS = CYBERDECK_CSS
    TITLE = "FREESIDE OS INSTALLER"
    SUB_TITLE = "System Construct Deployment Interface v0.1.0"

    def __init__(
        self,
        *,
        mode: str = "wizard",
        plan_only: bool = False,
        dry_run: bool = False,
    ) -> None:
        super().__init__()
        self.mode = mode
        self._plan_only = plan_only
        self._dry_run = dry_run
        self._plan = FreesideInstallation()
        self._passphrase = ""
        self._result_plan: FreesideInstallation | None = None

    @property
    def dry_run(self) -> bool:
        """Whether dry-run execution is active."""
        return self._dry_run

    @property
    def plan_only(self) -> bool:
        """Whether the app is running in plan-only mode."""
        return self._plan_only

    @property
    def plan(self) -> FreesideInstallation:
        """The active installation config being edited."""
        return self._plan

    @property
    def passphrase(self) -> str:
        """The LUKS encryption passphrase."""
        return self._passphrase

    @passphrase.setter
    def passphrase(self, value: str) -> None:
        self._passphrase = value

    @property
    def result_plan(self) -> FreesideInstallation | None:
        """The final confirmed installation config result."""
        return self._result_plan

    @result_plan.setter
    def result_plan(self, value: FreesideInstallation | None) -> None:
        self._result_plan = value

    def get_result(self) -> WizardResult:
        """Return the installation configuration and passphrase captured in the wizard."""
        return WizardResult(plan=self.result_plan, passphrase=self.passphrase)

    def on_mount(self) -> None:
        if self.mode == "hydration":
            from freeside_installer.tui.screens.hydration import HydrationScreen
            self.push_screen(HydrationScreen())
        else:
            from freeside_installer.tui.screens.partitions import PartitionsScreen
            self.push_screen(PartitionsScreen())
