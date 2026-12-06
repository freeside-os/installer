"""Screen 2: Security, profile selection & cowboy account registration."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Checkbox, Footer, Header, Input, Label, RadioButton, RadioSet, Static

from freeside_installer.models import CryptoConfig, IdentityConfig, UserConfig
from freeside_installer.tui.widgets import StepHeader
from freeside_installer.utils.password import hash_password


class IdentityScreen(Screen):
    """Screen 2: LUKS2 encryption, target profile, and admin account creation."""

    BINDINGS = [
        Binding("escape", "go_back", "Back"),
    ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with VerticalScroll(classes="screen-body"):
            with Vertical(classes="wizard-container"):
                yield StepHeader(
                    "Security & Account",
                    "Configure LUKS2 encryption, target profile, and admin user",
                    step=2,
                    total=3,
                )
                with Vertical(classes="section-card"):
                    yield Static("LUKS2 Disk Encryption", classes="section-title")
                    if self.app.plan_only:
                        yield Static(
                            "LUKS2 decryption key setup. "
                            "[#f59e0b]Passphrase is not saved to the plan TOML file; you can leave this blank.[/#f59e0b]",
                            classes="field-hint",
                        )
                    else:
                        yield Static(
                            "Set a strong passphrase for your LUKS2 encrypted root volume. "
                            "This passphrase is your last-resort recovery key.",
                            classes="field-hint",
                        )
                    yield Label("Master Passphrase", classes="field-label")
                    yield Input(placeholder="Enter passphrase…", password=True, id="passphrase")
                    yield Label("Confirm Passphrase", classes="field-label")
                    yield Input(placeholder="Confirm passphrase…", password=True, id="passphrase-confirm")
                    yield Checkbox(
                        "Enroll TPM2 hardware security chip for automatic unsealing",
                        id="tpm2-enroll",
                        value=True,
                    )
                with Vertical(classes="section-card"):
                    yield Static("Target Profile", classes="section-title")
                    with RadioSet(id="profile-select"):
                        yield RadioButton("Desktop", value=True, id="profile-desktop")
                        yield RadioButton("Server", id="profile-server")
                    yield Static(
                        "Hostname, locale, keymap, timezone, and machine-id will be prompted on first boot.",
                        classes="field-hint",
                    )
                with Vertical(classes="section-card"):
                    yield Static("Admin Account", classes="section-title")
                    yield Label("Username", classes="field-label")
                    yield Input(placeholder="case", id="username")
                    yield Label("Password", classes="field-label")
                    yield Input(placeholder="Enter password…", password=True, id="password")
                    yield Label("Confirm Password", classes="field-label")
                    yield Input(placeholder="Confirm password…", password=True, id="password-confirm")
                yield Static("", id="error-label", classes="error-banner")
        with Horizontal(classes="action-bar"):
            yield Button("← Back", id="btn-back", variant="default")
            yield Static("", classes="action-spacer")
            yield Button("Next →", id="btn-next", variant="primary")
        yield Footer()

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "password-confirm":
            self._commit_and_advance()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-back":
            self.action_go_back()
        elif event.button.id == "btn-next":
            self._commit_and_advance()

    def _commit_and_advance(self) -> None:
        error_label = self.query_one("#error-label", Static)
        passphrase = self.query_one("#passphrase", Input).value
        passphrase_confirm = self.query_one("#passphrase-confirm", Input).value
        username = self.query_one("#username", Input).value.strip()
        password = self.query_one("#password", Input).value
        confirm = self.query_one("#password-confirm", Input).value

        if not passphrase:
            if not self.app.plan_only:
                error_label.update("⚠ LUKS2 passphrase must not be empty.")
                return
        elif passphrase != passphrase_confirm:
            error_label.update("⚠ LUKS2 passphrases do not match.")
            return

        if not username:
            error_label.update("⚠ Username must not be empty.")
            return
        if not password:
            error_label.update("⚠ User password must not be empty.")
            return
        if password != confirm:
            error_label.update("⚠ User passwords do not match.")
            return

        tpm2 = self.query_one("#tpm2-enroll", Checkbox).value
        radio_set = self.query_one("#profile-select", RadioSet)
        profile = "desktop" if radio_set.pressed_index == 0 else "server"

        self.app.plan.crypto = CryptoConfig(tpm2_enroll=tpm2)
        # Store passphrase on app — NOT in plan (never written to TOML)
        self.app.passphrase = passphrase

        password_hash = hash_password(password)
        self.app.plan.identity = IdentityConfig(profile=profile)
        self.app.plan.user = UserConfig(
            username=username,
            password_hash=password_hash,
            home_dir=f"/home/{username}",
            shell="/bin/fish",
        )

        from freeside_installer.tui.screens.review import ReviewScreen
        self.app.push_screen(ReviewScreen())
