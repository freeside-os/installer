"""Post-boot profile hydration.

Coordinates the HydrationService to complete the installation by establishing
network connectivity and running straylight sync to pull the target profile's
delta packages.
"""

from __future__ import annotations

import logging
from pathlib import Path

from freeside_installer.guards import assert_installed_environment
from freeside_installer.plan_io import read_plan
from freeside_installer.services.hydration import HydrationService
from freeside_installer.services.runner import CommandRunner

logger = logging.getLogger(__name__)

# Location of the staged plan on the installed system
STAGED_PLAN_PATH = Path("/var/lib/freeside/installation-plan.toml")


def execute_hydrate(*, dry_run: bool = False) -> None:
    """Execute the complete post-boot profile hydration.

    Workflow:
      1. Environment guard (must be on installed Freeside, not Live ISO)
      2. Read the staged installation config
      3. Detect network interfaces
      4. Wait for connectivity (60s timeout)
      5. Run straylight sync --profile <profile>
      6. Disable freeside-hydrate.service
    """
    assert_installed_environment()

    plan = read_plan(STAGED_PLAN_PATH)
    logger.info(
        "Hydrating profile '%s' on host '%s'",
        plan.identity.profile,
        plan.identity.hostname,
    )

    runner = CommandRunner(dry_run=dry_run)
    hydration = HydrationService(runner)

    interfaces = hydration.detect_interfaces()
    logger.info("Detected %d network interface(s): %s", len(interfaces), [i.name for i in interfaces])

    connected = hydration.wait_for_connectivity(timeout=60)
    if not connected:
        raise RuntimeError(
            "Failed to establish network connectivity within 60 seconds. "
            "Connect a network cable or run 'nmtui' to configure Wi-Fi, then retry."
        )

    hydration.run_straylight_sync(plan.identity.profile)
    hydration.disable_hydration_service()

    logger.info("Hydration complete. System ready — please reboot.")
