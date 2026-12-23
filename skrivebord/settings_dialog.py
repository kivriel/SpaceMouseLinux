"""Live movement tuning and settings transfer."""
from pathlib import Path

from gi.repository import GLib, Gtk

import button_map as bm


def choose(parent, exporting):
    action = Gtk.FileChooserAction.SAVE if exporting else Gtk.FileChooserAction.OPEN
    verb = "Export" if exporting else "Import"
    dialog = Gtk.FileChooserDialog(title=f"{verb} settings", transient_for=parent,
                                   modal=True, action=action, local_only=True)
    dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL,
                       "Export" if exporting else "Review", Gtk.ResponseType.OK)
    files = Gtk.FileFilter()
    files.set_name("Settings (*.json)")
    files.add_pattern("*.[jJ][sS][oO][nN]")
    dialog.add_filter(files)
    if exporting:
        dialog.set_current_name("3d-space-mouse-settings.json")
        dialog.set_do_overwrite_confirmation(True)
    try:
        if dialog.run() == Gtk.ResponseType.OK and dialog.get_filename():
            return Path(dialog.get_filename())
    finally:
        dialog.destroy()


def confirm(parent, data):
    dialog = Gtk.Dialog(title="Replace your current settings?", transient_for=parent, modal=True)
    dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Replace settings", Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.CANCEL)
    area = dialog.get_content_area()
    area.set_border_width(16)
    area.set_spacing(10)
    area.add(Gtk.Label(label="Check shortcuts carefully. A button may edit or delete items in Onshape."))
    rows = [f"Button {i}    {bm.describe(a)}" for i, a in data["buttons"].items()]
    rows.append("\n" + "   ".join(f"{k.title()} {data['speeds'][k]}%" for k in bm.SPEEDS))
    rows.append("\nAxis    Effective speed    Dead zone    Direction")
    axes = bm.effective_axes(data)
    for name in bm.NAMES:
        gain, zone, direction = axes[name]
        rows.append(f"{name}         {gain * 100:g}%              {zone}              {direction}")
    scroll = Gtk.ScrolledWindow(min_content_height=300)
    scroll.add(Gtk.Label(label="\n".join(rows), xalign=0, yalign=0, selectable=True))
    area.add(scroll)
    dialog.show_all()
    try:
        return dialog.run() == Gtk.ResponseType.OK
    finally:
        dialog.destroy()


class SettingsDialog(Gtk.Dialog):
    def __init__(self, monitor):
        super().__init__(title="Settings", transient_for=monitor, modal=True)
        self.monitor = monitor
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        self.pending = None
        self.loading = False
        self.speeds = {}
        self.axes = {}
        self.tabs = Gtk.Notebook()
        body = self.get_content_area()
        body.set_border_width(12)
        body.set_spacing(8)
        body.add(self.tabs)
        self.status = Gtk.Label(xalign=0, wrap=True, max_width_chars=65)
        body.add(self.status)
        self.motion = self.page("Sensitivity")
        self.build_motion()
        area = self.page("Import & export")
        area.add(Gtk.Label(label="Personal settings file", xalign=0))
        area.add(Gtk.Label(label=str(bm.SETTINGS), selectable=True, xalign=0,
                           wrap=True, max_width_chars=60))
        self.source = Gtk.Label(xalign=0, selectable=True, wrap=True, max_width_chars=60)
        area.add(self.source)
        self.update_source()
        area.add(Gtk.Separator())
        area.add(Gtk.Label(label="Transfer all button assignments, shortcuts and axis settings in one JSON file.",
                           xalign=0, wrap=True, max_width_chars=60))
        buttons = Gtk.Box(spacing=10)
        area.add(buttons)
        for title, exporting in (("Export settings…", True), ("Import settings…", False)):
            button = Gtk.Button(label=title)
            button.connect("clicked", self.transfer, exporting)
            buttons.add(button)
        try:
            self.reset_session(bm.current())
        except (OSError, ValueError) as exc:
            self.motion.set_sensitive(False)
            self.tabs.set_current_page(1)
            self.status.set_text(str(exc))
        self.connect("response", lambda *_: self.flush())
        self.connect("destroy", lambda *_: self.stop_timer())
        self.show_all()

    def page(self, name):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=16)
        self.tabs.append_page(page, Gtk.Label(label=name))
        return page

    def build_motion(self):
        self.motion.add(Gtk.Label(label="Changes save automatically. Click the Onshape view to try them.",
                                  xalign=0))
        grid = Gtk.Grid(column_spacing=14, row_spacing=6)
        self.motion.add(grid)
        for i, key in enumerate((*bm.SPEEDS, "zone")):
            zone = key == "zone"
            caption = "Dead zone" if zone else f"{key.title()} speed"
            grid.attach(Gtk.Label(label=caption, xalign=0), 0, i, 1, 1)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 349 if zone else 300, 1)
            scale.set_draw_value(False)
            scale.set_hexpand(True)
            scale.set_size_request(220, -1)
            scale.add_mark(10 if zone else 100, Gtk.PositionType.BOTTOM, None)
            scale.connect("value-changed", self.changed)
            grid.attach(scale, 1, i, 1, 1)
            value = Gtk.Label(xalign=1, width_chars=6)
            grid.attach(value, 2, i, 1, 1)
            if zone:
                self.zone, self.zone_text = scale, value
                scale.set_tooltip_text("Ignore small movements near the center. Sets all six axes.")
            else:
                self.speeds[key] = scale, value
                scale.set_tooltip_text("100% is normal speed. Set to 0% to stop this motion.")
        self.details = Gtk.Expander(label="Individual axes")
        self.motion.add(self.details)
        table = Gtk.Grid(column_spacing=14, row_spacing=4, margin_top=8)
        self.details.add(table)
        for i, title in enumerate(("Axis", "Speed (%)", "Dead zone", "Invert", "Effective")):
            table.attach(Gtk.Label(label=title, xalign=0), i, 0, 1, 1)
        for i, name in enumerate(bm.NAMES, 1):
            title = f"{name} · {bm.GROUPS[name].title()}"
            speed = Gtk.SpinButton.new_with_range(0, 1000, 1)
            speed.set_digits(1)
            zone = Gtk.SpinButton.new_with_range(0, 349, 1)
            invert = Gtk.CheckButton()
            total = Gtk.Label(xalign=1)
            self.axes[name] = speed, zone, invert, total
            for j, widget in enumerate((Gtk.Label(label=title, xalign=0), speed, zone, invert, total)):
                table.attach(widget, j, i, 1, 1)
            for widget, field in ((speed, "speed"), (zone, "dead zone"), (invert, "invert")):
                widget.get_accessible().set_name(f"{name} {field}")
            speed.connect("value-changed", self.changed)
            zone.connect("value-changed", self.changed)
            invert.connect("toggled", self.changed)
        row = Gtk.Box(spacing=8)
        self.motion.add(row)
        reset = Gtk.Button(label="Restore defaults")
        reset.connect("clicked", lambda *_: self.restore(bm.profile(bm.defaults(), bm.base_axes())))
        reset.set_tooltip_text("Reset movement only. Keep your button assignments.")
        row.add(reset)
        self.undo = Gtk.Button(label="Undo changes")
        self.undo.connect("clicked", lambda *_: self.restore(self.initial))
        self.undo.set_tooltip_text("Return to the movement settings you opened or last imported.")
        row.add(self.undo)

    def reset_session(self, data):
        self.initial = data
        self.motion.set_sensitive(True)
        self.fill(data)
        self.refresh_values(data)

    def fill(self, data):
        self.loading = True
        try:
            for key, (scale, _) in self.speeds.items():
                scale.set_value(data["speeds"][key])
            for name, (speed, zone, invert, _) in self.axes.items():
                gain, dead, direction = data["axes"][name]
                speed.set_value(gain * 100)
                zone.set_value(dead)
                invert.set_active(direction == "invert")
        finally:
            self.loading = False

    def values(self):
        speeds = {key: round(scale.get_value()) for key, (scale, _) in self.speeds.items()}
        axes = {name: [speed.get_value() / 100, zone.get_value_as_int(),
                       "invert" if invert.get_active() else "normal"]
                for name, (speed, zone, invert, _) in self.axes.items()}
        return bm.profile(self.initial["buttons"], axes, speeds)

    def refresh_values(self, data):
        for key, (_, label) in self.speeds.items():
            label.set_text(f"{data['speeds'][key]}%")
        zones = {v[1] for v in data["axes"].values()}
        self.loading = True
        self.zone.set_value(sum(v[1] for v in data["axes"].values()) / 6)
        self.loading = False
        self.zone_text.set_text(str(next(iter(zones))) if len(zones) == 1 else "Mixed")
        for name, (gain, _, _) in bm.effective_axes(data).items():
            self.axes[name][3].set_text(f"{gain * 100:.1f}%")
        self.undo.set_sensitive(data != self.initial)

    def restore(self, data):
        self.fill(data)
        self.changed(None)

    def changed(self, widget):
        if self.loading:
            return
        if widget is self.zone:
            self.loading = True
            for _, zone, _, _ in self.axes.values():
                zone.set_value(round(self.zone.get_value()))
            self.loading = False
        self.refresh_values(self.values())
        if self.pending is None:
            self.pending = GLib.timeout_add(120, self.flush)

    def stop_timer(self):
        if self.pending is not None:
            GLib.source_remove(self.pending)
            self.pending = None

    def flush(self):
        if self.pending is None:
            return False
        self.stop_timer()
        try:
            data = self.values()
            data["buttons"] = bm.read()
            bm.apply(data)
            self.monitor.reload()
            self.update_source()
            self.status.set_text("Movement settings saved.")
        except (OSError, ValueError) as exc:
            self.status.set_text(f"Could not save movement settings. {exc}")
            try:
                saved = bm.current()
                self.fill(saved)
                self.refresh_values(saved)
            except (OSError, ValueError):
                self.motion.set_sensitive(False)
        return False

    def update_source(self):
        if bm.SETTINGS.exists():
            text = "The monitor and Onshape use this file."
        elif bm.LEGACY.exists():
            text = f"Using earlier button assignments until you save or import:\n{bm.LEGACY}"
        else:
            text = "Using defaults. Saving or importing creates this file."
        self.source.set_text(text)

    def transfer(self, button, exporting):
        self.flush()
        self.status.set_text("")
        path = choose(self, exporting)
        if path is None:
            return
        try:
            if exporting:
                bm.export(path)
                self.status.set_text(f"Settings exported to {path}")
            else:
                data = bm.parse_file(path)
                if not confirm(self, data):
                    return
                bm.apply(data)
                self.reset_session(data)
                self.update_source()
                self.monitor.reload()
                self.status.set_text(f"Settings imported from {path}")
        except (ValueError, OSError) as exc:
            self.status.set_text(f"Could not {'export' if exporting else 'import'} settings. {exc}")


def open_settings(button):
    dialog = SettingsDialog(button.get_toplevel())
    try:
        dialog.run()
    finally:
        dialog.destroy()
