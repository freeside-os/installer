"""Freeside OS Installer CLI entry point.

Provides subcommands to plan, apply, install, or run post-install hydration.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import click

from freeside_installer.guards import assert_installed_environment, assert_live_environment


def run_safely(func, *args, **kwargs) -> None:
    """Execute a function and print any exception cleanly to stderr, suppressing tracebacks."""
    try:
        func(*args, **kwargs)
    except Exception as exc:
        click.secho(f"\n[-] Error: {exc}", fg="red", err=True)
        import traceback
        tb = sys.exc_info()[2]
        if tb:
            summary = traceback.extract_tb(tb)
            if summary:
                last_frame = summary[-1]
                click.secho(f"    (at {Path(last_frame.filename).name}:{last_frame.lineno} in {last_frame.name})", fg="yellow", err=True)
        sys.exit(1)


@click.group(invoke_without_command=True)
@click.pass_context
def main(ctx: click.Context) -> None:
    """Freeside OS Installation & Provisioning Terminal."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(install)


@main.command()
@click.option(
    "-o",
    "--output",
    type=click.Path(),
    default="/tmp/installation-plan.toml",
    help="Destination path for the generated TOML plan.",
)
def plan(output: str) -> None:
    """Run TUI wizard to capture system configuration and write to file."""
    from freeside_installer.usecases.plan_wizard import run_wizard
    from freeside_installer.plan_io import write_plan

    wizard_result = run_wizard(plan_only=True)
    if wizard_result.plan is not None:
        write_plan(wizard_result.plan, Path(output))
        click.echo(f"Plan successfully generated and written to {output}")


@main.command()
@click.argument("plan_path", type=click.Path(exists=True))
@click.option(
    "--passphrase-file",
    type=click.Path(exists=True),
    help="Path to a file containing the LUKS passphrase.",
)
def apply(plan_path: str, passphrase_file: str | None) -> None:
    """Apply an existing installation plan (Stage 1 bootstrap)."""
    assert_live_environment()
    from freeside_installer.plan_io import read_plan
    from freeside_installer.usecases.bootstrap import execute_bootstrap

    installation_config = read_plan(Path(plan_path))

    passphrase = ""
    if passphrase_file:
        try:
            passphrase = Path(passphrase_file).read_text(encoding="utf-8").strip()
        except OSError as exc:
            click.echo(f"Error reading passphrase file: {exc}", err=True)
            sys.exit(1)

    if not passphrase:
        passphrase = os.environ.get("LUKS_PASSPHRASE", "").strip()

    if not passphrase:
        passphrase = click.prompt("LUKS passphrase", hide_input=True)

    run_safely(execute_bootstrap, installation_config, passphrase=passphrase)


@main.command()
def install() -> None:
    """Run the TUI wizard and immediately execute the installation (plan + apply)."""
    from freeside_installer.usecases.plan_wizard import run_wizard
    from freeside_installer.usecases.bootstrap import execute_bootstrap

    wizard_result = run_wizard()
    if wizard_result.plan is None:
        return

    assert_live_environment()

    passphrase = wizard_result.passphrase
    if not passphrase:
        passphrase = os.environ.get("LUKS_PASSPHRASE", "").strip()
    if not passphrase:
        passphrase = click.prompt("LUKS passphrase", hide_input=True)

    run_safely(execute_bootstrap, wizard_result.plan, passphrase=passphrase)


@main.command(name="post-install")
def post_install() -> None:
    """Stage 2: Post-boot profile hydration via straylight sync."""
    assert_installed_environment()
    from freeside_installer.usecases.hydrate import execute_hydrate

    run_safely(execute_hydrate)


if __name__ == "__main__":
    main()
