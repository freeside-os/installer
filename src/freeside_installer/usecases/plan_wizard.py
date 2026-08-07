"""Plan wizard use case: Interactive TUI → FreesideInstallation."""

from __future__ import annotations

import logging

from freeside_installer.models import FreesideInstallation, WizardResult

logger = logging.getLogger(__name__)


def run_wizard(*, plan_only: bool = False, dry_run: bool = False) -> WizardResult:
    """Launch the interactive TUI wizard and return the resulting plan and passphrase.

    Walks the user through all wizard screens:
      1. Partition strategy selection
      2. Cryptographic interlocks (passphrase, TPM2)
      3. Identity & cowboy registration
      4. Locales & timezone
      5. Review & confirmation

    Args:
      plan_only: If True, indicates the run is only planning and the passphrase is optional.
      dry_run: If True, executes installation commands in dry-run mode.

    Returns:
      A WizardResult object containing the validated FreesideInstallation and passphrase.
    """
    from freeside_installer.tui.app import FreesideInstallerApp

    app = FreesideInstallerApp(mode="wizard", plan_only=plan_only, dry_run=dry_run)
    app.run()

    if app.result_plan is None:
        logger.info("Wizard exited without confirmation.")
        return WizardResult()

    return app.get_result()
