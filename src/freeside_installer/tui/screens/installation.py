"""Installation progress screen displaying step progress, live status, and raw logs."""

from __future__ import annotations

import asyncio

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, ProgressBar, RichLog, Static

from freeside_installer.tui.widgets import StepHeader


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
    InstallationScreen #log-card {
        display: none;
    }
    InstallationScreen #log-card.visible {
        display: block;
    }
    InstallationScreen RichLog {
        height: 14;
    }
    """

    def __init__(self, *, dry_run: bool = False) -> None:
        super().__init__()
        self.dry_run = dry_run
        self._show_raw = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with VerticalScroll(classes="screen-body"):
            with Vertical(classes="wizard-container"):
                yield StepHeader(
                    "Stage 1 Installation",
                    "Deploying Freeside OS core system to target storage",
                    badge="EXECUTING",
                )
                with Vertical(classes="section-card"):
                    yield Static("Overall Progress", classes="section-title")
                    yield ProgressBar(total=100, show_percentage=True, id="install-bar")
                    yield Static("Initializing installation pipeline...", id="status-msg")
                with Vertical(id="log-card", classes="section-card"):
                    yield Static("Command Output", classes="section-title")
                    yield RichLog(id="raw-log", highlight=True, markup=True, wrap=True)
        with Horizontal(classes="action-bar"):
            yield Button("Show Raw Output \\[D]", id="btn-toggle-raw", variant="default")
            yield Static("", classes="action-spacer")
            yield Button("▶ Exit / Reboot", id="btn-reboot", variant="primary", disabled=True)
        yield Footer()

    def on_mount(self) -> None:
        self.run_worker(self._run_installation(), exclusive=True)

    def action_toggle_raw(self) -> None:
        """Toggle visibility of the raw command output log."""
        self._show_raw = not self._show_raw
        card = self.query_one("#log-card", Vertical)
        btn = self.query_one("#btn-toggle-raw", Button)

        if self._show_raw:
            card.add_class("visible")
            btn.label = "Hide Raw Output \\[D]"
        else:
            card.remove_class("visible")
            btn.label = "Show Raw Output \\[D]"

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
        status.update(f"[bold #00e5a0]Step {step}/{total_steps}: {description}[/bold #00e5a0]")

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
            status.update("[#f59e0b]Starting Stage 1 bootstrap...[/#f59e0b]")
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
                "[bold #34d399]✓ Stage 1 System Installation Completed Successfully![/bold #34d399]\n"
                "[bold #f59e0b]1. Reboot into the installed system.\n"
                "2. Complete the systemd-firstboot configuration prompts.\n"
                "3. Run 'straylight sync' on first login to hydrate your selected profile.[/bold #f59e0b]"
            )
            log.write("[bold #34d399]✓ System bootstrap completed successfully. Unmounted and sealed.[/bold #34d399]")
            log.write("[bold #f59e0b]Next steps: 1) Reboot, 2) Complete systemd-firstboot, 3) Run 'straylight sync' on first login.[/bold #f59e0b]")
            reboot_btn.disabled = False
        except Exception as exc:
            status.update(f"[bold #f87171]✗ Installation failed: {exc}[/bold #f87171]")
            log.write(f"[bold #f87171]✗ ERROR: Installation aborted due to exception: {exc}[/bold #f87171]")
            if not self._show_raw:
                self.action_toggle_raw()
            reboot_btn.disabled = False
