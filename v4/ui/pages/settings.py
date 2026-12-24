"""The Settings page: what applies to every style, this computer, and moving all settings."""
import sys

from ...core import settings
from ..theme import MUTED, WARN


class Settings:
    def __init__(self, ui):
        self.ui = ui

    def show(self):
        ui, px = self.ui, self.ui.px
        app = ui.data["app"]
        card = ui.card("Lights", span=2)
        ui.label(card, "Turn off when the computer is idle", 10, MUTED).pack(anchor="w", pady=(0, px(6)))
        ui.choices(card, [(0, "Never"), (5, "5 min"), (15, "15 min"), (30, "30 min"), (60, "1 hour")],
                   app["idle_minutes"], lambda v: ui.change(app, idle_minutes=v))
        card = ui.card("This computer", span=2, row=1)
        row = ui.line(card)
        if sys.platform != "win32":
            from ...system import desktop
            on = desktop.starts_at_login()

            def login():
                try:
                    desktop.start_at_login(not on)
                except OSError as error:
                    ui.note(f"Could not change login startup: {error.strerror}", WARN)
                    return
                ui.show("settings")
            ui.button(row, "Start at login: " + ("on" if on else "off"), login, on).pack(
                side="left", padx=(0, px(6)))
        ui.button(row, "Export settings...", self.export).pack(side="left", padx=(0, px(6)))
        ui.button(row, "Import settings...", self.load_file).pack(side="left")
        ui.label(card, f"Settings and status.log are in {settings.FOLDER}", 9, MUTED).pack(
            anchor="w", pady=(px(10), 0))

    def export(self):
        self.ui.export_as("v4-lighting.json", self.ui.data, "Settings exported")

    def load_file(self):
        self.ui.ask_file(self.import_from)

    def import_from(self, path):
        ui = self.ui
        try:
            data, problems = settings.read(path)
        except (OSError, ValueError) as error:
            ui.note(f"Could not import: {error}", WARN)
            return
        ui.data = settings.combine(ui.data, data)
        ui.save()
        ui.show(ui.page)
        ui.warn_import("Some values were invalid. Styles use their defaults, profiles and rules were left out:", problems)
