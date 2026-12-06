"""Stage 2 hydration screen: network selection and straylight sync progress."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, RichLog, Static

from freeside_installer.tui.widgets import StepHeader, render_interface_table


class HydrationScreen(Screen):
    """Stage 2 post-boot hydration interface.

    Displays hardware target, network interface status, and
    live straylight sync progress output.
    """

    BINDINGS = [
        Binding("b", "begin_hydration", "Begin Hydration"),
        Binding("q", "app.quit", "Quit"),
    ]

    DEFAULT_CSS = """
    HydrationScreen RichLog {
        height: 12;
    }
    """

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        plan = self.app.plan
        with VerticalScroll(classes="screen-body"):
            with Vertical(classes="wizard-container"):
                yield StepHeader(
                    "Profile Hydration",
                    "Establish network connectivity and sync target profile",
                    badge="STAGE 2",
                )
                with Vertical(classes="section-card"):
                    yield Static("Target & Network", classes="section-title")
                    if plan:
                        yield Static(
                            f"Target Profile: [bold #00e5a0]{plan.identity.profile}[/bold #00e5a0]"
                        )
                    yield Static(
                        "The core system initialized offline. Establish an active network link to pull delta packages.",
                        classes="field-hint",
                    )
                    yield Static("", id="nic-list")
                with Vertical(classes="section-card"):
                    yield Static("Sync Progress", classes="section-title")
                    yield RichLog(id="sync-log", highlight=True, markup=True, wrap=True)
                yield Static("", id="status-label", classes="status-banner")
        with Horizontal(classes="action-bar"):
            yield Button("Skip (manual setup)", id="btn-skip", variant="default")
            yield Static("", classes="action-spacer")
            yield Button("▶ Begin Hydration", id="btn-begin", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        self._detect_interfaces()

    def _detect_interfaces(self) -> None:
        try:
            from freeside_installer.services.hydration import HydrationService
            from freeside_installer.services.runner import CommandRunner

            runner = CommandRunner(dry_run=False)
            hydration = HydrationService(runner)
            interfaces = hydration.detect_interfaces()
            self.query_one("#nic-list", Static).update(render_interface_table(interfaces))
        except Exception as exc:
            self.query_one("#nic-list", Static).update(
                f"[bold #f87171]Could not detect interfaces: {exc}[/bold #f87171]"
            )

    def action_begin_hydration(self) -> None:
        self.run_worker(self._run_hydration(), exclusive=True)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-begin":
            self.action_begin_hydration()
        elif event.button.id == "btn-skip":
            self.app.exit()

    async def _run_hydration(self) -> None:
        log = self.query_one("#sync-log", RichLog)
        status = self.query_one("#status-label", Static)
        try:
            from freeside_installer.usecases.hydrate import execute_hydrate

            status.update("[#f59e0b]Running Stage 2 hydration…[/#f59e0b]")
            execute_hydrate()
            log.write("[bold #34d399]✓ Hydration complete. Please reboot.[/bold #34d399]")
            status.update("[bold #34d399]✓ Done[/bold #34d399]")
        except Exception as exc:
            log.write(f"[bold #f87171]✗ Hydration failed: {exc}[/bold #f87171]")
            status.update("[bold #f87171]✗ Failed — see log above[/bold #f87171]")
