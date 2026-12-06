"""Review screen: Rich deployment summary and TOML preview before committing."""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Static

from freeside_installer.plan_io import write_plan
from freeside_installer.tui.widgets import (
    StepHeader,
    render_plan_summary,
    render_plan_toml_syntax,
)


class ReviewScreen(Screen):
    """Review and confirm the installation plan before executing."""

    BINDINGS = [
        Binding("escape", "go_back", "Back"),
        Binding("f2", "export_plan", "Export TOML"),
        Binding("f3", "toggle_toml", "Toggle TOML"),
        Binding("enter", "commit", "Commit"),
    ]

    DEFAULT_CSS = """
    ReviewScreen #toml-card {
        display: none;
    }
    ReviewScreen #toml-card.visible {
        display: block;
    }
    """

    def __init__(self) -> None:
        super().__init__()
        self._show_toml = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        is_plan_only = self.app.plan_only
        commit_label = "✓ Save Plan" if is_plan_only else "▶ Commit to Metal"

        with VerticalScroll(classes="screen-body"):
            with Vertical(classes="wizard-container"):
                yield StepHeader(
                    "Review & Confirm",
                    "Verify your deployment blueprint before writing to disk",
                    step=3,
                    total=3,
                )
                with Vertical(classes="section-card"):
                    yield Static("Deployment Summary", classes="section-title")
                    yield Static("", id="plan-summary")
                with Vertical(id="toml-card", classes="section-card"):
                    yield Static("Raw TOML Blueprint", classes="section-title")
                    yield Static("", id="plan-toml")
                yield Static("", id="status-label", classes="status-banner")
        with Horizontal(classes="action-bar"):
            yield Button("← Back", id="btn-back", variant="default")
            yield Static("", classes="action-spacer")
            yield Button("Show TOML \\[F3]", id="btn-toggle-toml", variant="default")
            yield Button("Export TOML \\[F2]", id="btn-export", variant="default")
            yield Button(commit_label, id="btn-commit", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        self._render_plan()

    def _render_plan(self) -> None:
        self.query_one("#plan-summary", Static).update(render_plan_summary(self.app.plan))
        self.query_one("#plan-toml", Static).update(render_plan_toml_syntax(self.app.plan))

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def action_toggle_toml(self) -> None:
        self._show_toml = not self._show_toml
        card = self.query_one("#toml-card", Vertical)
        btn = self.query_one("#btn-toggle-toml", Button)
        if self._show_toml:
            card.add_class("visible")
            btn.label = "Hide TOML \\[F3]"
        else:
            card.remove_class("visible")
            btn.label = "Show TOML \\[F3]"

    def action_export_plan(self) -> None:
        export_path = Path("/tmp/installation-plan.toml")
        write_plan(self.app.plan, export_path)
        self.query_one("#status-label", Static).update(
            f"✓ Blueprint exported to {export_path}"
        )

    def action_commit(self) -> None:
        self.app.result_plan = self.app.plan
        if self.app.plan_only:
            self.app.exit()
        else:
            from freeside_installer.tui.screens.installation import InstallationScreen
            self.app.push_screen(InstallationScreen(dry_run=self.app.dry_run))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-back":
            self.action_go_back()
        elif event.button.id == "btn-toggle-toml":
            self.action_toggle_toml()
        elif event.button.id == "btn-export":
            self.action_export_plan()
        elif event.button.id == "btn-commit":
            self.action_commit()
