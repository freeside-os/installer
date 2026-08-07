"""Installation progress screen displaying step progress, live status, and raw logs."""

from __future__ import annotations

import asyncio
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label, ProgressBar, RichLog, Static


class InstallationScreen(Screen):
    """Stage 1 system installation execution interface.

    Displays real-time progress bar, active operation status, and a toggleable
    raw output log panel (press 'd' to toggle).
    """

    BINDINGS = [
        Binding("d", "toggle_raw", "Toggle Raw Output"),
        Binding("q", "app.quit", "Quit"),
    ]

    DEFAULT_CSS = """
    InstallationScreen RichLog {
        height: 12;
        margin-top: 1;
        display: none;
    }
    InstallationScreen RichLog.visible {
        display: block;
    }
    """

    def __init__(self, *, dry_run: bool = False) -> None:
        super().__init__()
        self.dry_run = dry_run
        self._show_raw = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static(
            "\n[bold cyan]FREESIDE OS STAGE 1 INSTALLATION[/bold cyan]"
            "  ───────────────────────────────────  [bold][EXECUTING][/bold]\n"
        )
        yield Label("[bold]Overall Progress:[/bold]")
        yield ProgressBar(total=100, show_percentage=True, id="install-bar")
        yield Static("", id="spacer-1")
        yield Label("[bold]Current Action:[/bold]")
        yield Static("Initializing installation pipeline...", id="status-msg")
        yield Static("", id="spacer-2")
        yield Button("Show Raw Output [D]", id="btn-toggle-raw", variant="default")
        yield RichLog(id="raw-log", highlight=True, markup=True, wrap=True)
        yield Static("", id="spacer-3")
        yield Button("▶ Exit / Reboot", id="btn-reboot", variant="primary", disabled=True)
        yield Footer()

    def on_mount(self) -> None:
        self.run_worker(self._run_installation(), exclusive=True)

    def action_toggle_raw(self) -> None:
        """Toggle visibility of the raw command output log."""
        self._show_raw = not self._show_raw
        log = self.query_one("#raw-log", RichLog)
        btn = self.query_one("#btn-toggle-raw", Button)

        if self._show_raw:
            log.add_class("visible")
            btn.label = "Hide Raw Output [D]"
        else:
            log.remove_class("visible")
            btn.label = "Show Raw Output [D]"

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-toggle-raw":
            self.action_toggle_raw()
        elif event.button.id == "btn-reboot":
            self.app.exit()

    def update_progress(self, step: int, total_steps: int, description: str) -> None:
        """Callback to update progress bar and status message."""
        percent = int((step / total_steps) * 100)
        bar = self.query_one("#install-bar", ProgressBar)
        status = self.query_one("#status-msg", Static)

        bar.progress = percent
        status.update(f"[bold green]Step {step}/{total_steps}: {description}[/bold green]")

    def append_log(self, line: str) -> None:
        """Callback to append raw log output line."""
        log = self.query_one("#raw-log", RichLog)
        log.write(line)

    async def _run_installation(self) -> None:
        from freeside_installer.usecases.bootstrap import execute_bootstrap

        bar = self.query_one("#install-bar", ProgressBar)
        status = self.query_one("#status-msg", Static)
        reboot_btn = self.query_one("#btn-reboot", Button)
        log = self.query_one("#raw-log", RichLog)

        plan = self.app.plan
        passphrase = self.app.passphrase

        def progress_cb(step: int, total: int, desc: str) -> None:
            self.app.call_from_thread(self.update_progress, step, total, desc)

        def output_cb(line: str) -> None:
            self.app.call_from_thread(self.append_log, line)

        try:
            status.update("[yellow]Starting Stage 1 bootstrap...[/yellow]")
            await asyncio.to_thread(
                execute_bootstrap,
                plan,
                passphrase=passphrase,
                dry_run=self.dry_run,
                progress_callback=progress_cb,
                output_callback=output_cb,
            )
            bar.progress = 100
            status.update(
                "[bold green]✓ Stage 1 System Installation Completed Successfully![/bold green]\n"
                "[bold yellow]Please restart the system to continue the installation.[/bold yellow]"
            )
            log.write("[bold green]✓ System bootstrap completed successfully. Unmounted and sealed.[/bold green]")
            log.write("[bold yellow]Please restart the system to continue the installation.[/bold yellow]")
            reboot_btn.disabled = False
        except Exception as exc:
            status.update(f"[bold red]✗ Installation failed: {exc}[/bold red]")
            log.write(f"[bold red]✗ ERROR: Installation aborted due to exception: {exc}[/bold red]")
            # Automatically show raw log on failure
            if not self._show_raw:
                self.action_toggle_raw()
            reboot_btn.disabled = False
