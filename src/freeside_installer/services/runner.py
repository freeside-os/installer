"""Subprocess execution wrapper for the Freeside installer.

CommandRunner is a service-level dependency injected into all other services.
It provides:
  - Optional superuser elevation per command
  - Dry-run mode (logs commands without executing)
  - Structured logging and error context
  - stdin piping for passphrase-based commands (e.g., cryptsetup)
"""

from __future__ import annotations

import logging
import subprocess
from collections.abc import Callable

logger = logging.getLogger(__name__)


def _redact_cmd(cmd: list[str]) -> str:
    """Format a command list for logs, callbacks, and errors with secret flag values masked."""
    out: list[str] = []
    redact_next = False
    for arg in cmd:
        if redact_next:
            out.append("<redacted>")
            redact_next = False
        elif arg in ("--password", "--passphrase"):
            out.append(arg)
            redact_next = True
        elif arg.startswith("--password="):
            out.append("--password=<redacted>")
        elif arg.startswith("--passphrase="):
            out.append("--passphrase=<redacted>")
        else:
            out.append(arg)
    return " ".join(out)


class InstallerError(Exception):
    """Raised when a subprocess command fails during installation."""

    def __init__(self, cmd: list[str], returncode: int, stderr: str = "") -> None:
        self.cmd = cmd
        self.returncode = returncode
        self.stderr = stderr
        cmd_str = _redact_cmd(cmd)
        super().__init__(f"Command failed (rc={returncode}): {cmd_str}\n{stderr}")


class CommandRunner:
    """Executes shell commands with optional superuser elevation and dry-run support.

    All installer services receive a shared CommandRunner instance,
    ensuring consistent logging, elevation policy, and testability.

    Usage:
        runner = CommandRunner(dry_run=False)
        runner.run(["mkfs.vfat", "-F32", "/dev/nvme0n1p1"], superuser=True)
    """

    def __init__(
        self,
        *,
        dry_run: bool = False,
        output_callback: Callable[[str], None] | None = None,
    ) -> None:
        self.dry_run = dry_run
        self.output_callback = output_callback
        self._executed_commands: list[list[str]] = []

    @property
    def history(self) -> list[list[str]]:
        """Commands that were executed (or would have been in dry-run mode)."""
        return list(self._executed_commands)

    def run(
        self,
        cmd: list[str],
        *,
        check: bool = True,
        capture: bool = False,
        superuser: bool = False,
        stdin_data: str | None = None,
        output_callback: Callable[[str], None] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        """Execute a shell command.

        Args:
            cmd: Command and arguments to execute.
            check: If True, raise InstallerError on non-zero exit.
            capture: If True, capture stdout/stderr instead of streaming.
            superuser: If True, prefix with 'run0'.
            stdin_data: Optional data to pipe to stdin.
            output_callback: Optional output streaming callback.

        Returns:
            CompletedProcess result.

        Raises:
            InstallerError: If check=True and the command exits non-zero.
        """
        cb = output_callback or self.output_callback
        effective_cmd = (["run0"] + cmd) if superuser else cmd
        self._executed_commands.append(effective_cmd)

        cmd_str = _redact_cmd(effective_cmd)
        if cb:
            cb(f"$ {cmd_str}")

        if self.dry_run:
            logger.info("[DRY-RUN] Would execute: %s", cmd_str)
            if cb:
                cb(f"[DRY-RUN] Executed: {cmd_str}")
            return subprocess.CompletedProcess(
                args=effective_cmd, returncode=0, stdout="", stderr=""
            )

        logger.debug("Executing: %s", cmd_str)
        result = subprocess.run(
            effective_cmd,
            text=True,
            capture_output=capture,
            input=stdin_data,
        )

        if cb:
            if result.stdout:
                for line in result.stdout.splitlines():
                    cb(line)
            if result.stderr:
                for line in result.stderr.splitlines():
                    cb(f"[err] {line}")

        if check and result.returncode != 0:
            if cb:
                cb(f"[ERROR] Command failed with exit code {result.returncode}")
            raise InstallerError(
                effective_cmd,
                result.returncode,
                result.stderr or "",
            )

        return result
