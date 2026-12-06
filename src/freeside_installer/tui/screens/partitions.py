"""Screen 1: Partition strategy selection."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Checkbox, DataTable, Footer, Header, Static

from freeside_installer.models import StorageConfig
from freeside_installer.services.runner import CommandRunner
from freeside_installer.tui.widgets import StepHeader, render_partition_status
from freeside_installer.utils.block_devices import BlockDevice, enumerate_block_devices


class PartitionsScreen(Screen):
    """Screen 1: Select EFI partition, root partition, and home layout."""

    BINDINGS = [
        Binding("c", "launch_cfdisk", "Launch cfdisk"),
        Binding("q", "app.quit", "Quit"),
    ]

    DEFAULT_CSS = """
    PartitionsScreen #device-table {
        height: auto;
        max-height: 7;
        margin-top: 1;
        margin-bottom: 1;
    }
    """

    def __init__(self) -> None:
        super().__init__()
        self._devices: list[BlockDevice] = []
        self._efi_device: str = ""
        self._root_device: str = ""

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with VerticalScroll(classes="screen-body"):
            with Vertical(classes="wizard-container"):
                yield StepHeader(
                    "Partition Strategy",
                    "Select target EFI and encrypted root partitions",
                    step=1,
                    total=3,
                )
                with Vertical(classes="section-card"):
                    yield Static("Block Devices & Target Assignment", classes="section-title")
                    yield Static(
                        "Highlight a row and press [bold #00e5a0]\\[E][/bold #00e5a0] for EFI, "
                        "[bold #00e5a0]\\[R][/bold #00e5a0] for Root, or "
                        "[bold #00e5a0]\\[C][/bold #00e5a0] to launch cfdisk.",
                        id="partition-hint",
                        classes="field-hint",
                    )
                    yield DataTable(id="device-table", cursor_type="row")
                    yield Static(render_partition_status("", ""), id="partition-summary")
                    yield Checkbox("Format ESP (mkfs.vfat)", id="format-efi", value=False)
                    yield Checkbox(
                        "Create @home Btrfs subvolume (no dedicated partition)",
                        id="btrfs-home",
                        value=True,
                    )
                yield Static("", id="error-label", classes="error-banner")
        with Horizontal(classes="action-bar"):
            yield Button("Launch cfdisk \\[C]", id="btn-cfdisk", variant="default")
            yield Static("", classes="action-spacer")
            yield Button("Next →", id="btn-next", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#device-table", DataTable)
        table.add_columns("Device", "Size", "FS", "UUID", "Part Type")
        self._load_devices()

    def _load_devices(self) -> None:
        try:
            self._devices = enumerate_block_devices()
        except Exception:
            self._devices = []
        self._refresh_table()

    def _refresh_table(self) -> None:
        table = self.query_one("#device-table", DataTable)
        table.clear()
        for dev in self._devices:
            table.add_row(
                dev.path,
                dev.size,
                dev.fstype or "—",
                (dev.uuid or "—")[:16],
                dev.parttypename or "—",
                key=dev.path,
            )

    def _update_partition_summary(self) -> None:
        self.query_one("#partition-summary", Static).update(
            render_partition_status(self._efi_device, self._root_device)
        )
        self.query_one("#error-label", Static).update("")

    def on_key(self, event) -> None:
        table = self.query_one("#device-table", DataTable)
        if table.cursor_row is None or not self._devices:
            return
        if event.key == "e":
            row_key, _ = table.coordinate_to_cell_key((table.cursor_row, 0))
            self._efi_device = str(row_key.value)
            self._update_partition_summary()
        elif event.key == "r":
            row_key, _ = table.coordinate_to_cell_key((table.cursor_row, 0))
            self._root_device = str(row_key.value)
            self._update_partition_summary()

    def action_launch_cfdisk(self) -> None:
        """Suspend TUI, launch cfdisk, then re-enumerate devices on return."""
        runner = CommandRunner()
        with self.app.suspend():
            try:
                runner.run(["cfdisk"], check=False, superuser=True)
            except Exception:
                pass
        self._load_devices()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-cfdisk":
            self.action_launch_cfdisk()
        elif event.button.id == "btn-next":
            self._commit_and_advance()

    def _commit_and_advance(self) -> None:
        error_label = self.query_one("#error-label", Static)
        if not self._efi_device:
            error_label.update("⚠ Please select an EFI partition (highlight row and press E).")
            return
        if not self._root_device:
            error_label.update("⚠ Please select a Root partition (highlight row and press R).")
            return
        if self._efi_device == self._root_device:
            error_label.update("⚠ EFI and Root partitions must be different devices.")
            return

        format_efi = self.query_one("#format-efi", Checkbox).value
        btrfs_home = self.query_one("#btrfs-home", Checkbox).value

        self.app.plan.storage = StorageConfig(
            efi_partition=self._efi_device,
            root_partition=self._root_device,
            format_efi=format_efi,
            create_btrfs_home_subvolume=btrfs_home,
        )
        from freeside_installer.tui.screens.identity import IdentityScreen
        self.app.push_screen(IdentityScreen())
