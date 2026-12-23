#!/usr/bin/python3
import ctypes as C
import time
from pathlib import Path
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib
from onshape_setup import open_setup
import assistance
from button_dialog import ButtonDialog
from settings_dialog import open_settings
import button_map as bm

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROFILE = ROOT / "konfigurasjon/standard.conf"
lib = C.CDLL(str(ROOT / "build/skrivebord/libmonitor.so"))
message = C.create_string_buffer(512)
buf = (message, len(message))
lib.connect_mouse.argtypes = [C.c_char_p, C.c_size_t]
lib.connect_mouse.restype = C.c_bool
lib.load_profile.argtypes = [C.c_char_p, *lib.connect_mouse.argtypes]
lib.load_profile.restype = C.c_bool
lib.sample_mouse.argtypes = [C.c_bool, C.POINTER(C.c_int), C.POINTER(C.c_uint32),
                             C.POINTER(C.c_int), *lib.connect_mouse.argtypes]
lib.sample_mouse.restype = C.c_int
lib.button_action.argtypes = [C.c_uint]
lib.button_action.restype = C.c_char_p
lib.pressed_buttons.restype = C.c_uint32

CSS = b"""
#base { background: #f1f5f9; }
#base label { color:#183450; font: 11pt Sans; }
#base #credit { color:#526880; font-size:9pt; }
#base #gift { color:#007467; font-size:9pt; font-style:italic; }
#base #title { font-size:18pt; font-weight:bold; }
#base #muted { color:#526880; font-size:10pt; }
#base #section { font-weight:bold; font-size:12pt; }
#base #number { font: bold 12pt monospace; }
#base #ok { color:#007467; font-weight:bold; }
#base #wait { color:#92540b; font-weight:bold; }
#card { background:white; border:1px solid #dae3ed; border-radius:12px; padding:16px; }
#base button { background:#fff; color:#183450; border:1px solid #c8d6e2;
 border-radius:7px; padding:7px 12px; box-shadow:none; text-shadow:none; }
#base button:hover { background:#e2eef8; }
#base button:checked { background:#183450; border-color:#183450; }
#base button:checked > label { color:white; }
#base menu menuitem label { color:inherit; }
"""


def box(parent, vertical=False, name="", expand=False):
    widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                     spacing=10)
    widget.set_name(name)
    parent.pack_start(widget, expand, True, 0)
    return widget


def label(parent, text, name="", expand=False):
    widget = Gtk.Label(label=text, xalign=0)
    widget.set_name(name)
    parent.pack_start(widget, expand, True, 0)
    return widget


class Meter(Gtk.DrawingArea):
    def __init__(self, rotation):
        super().__init__()
        self.set_size_request(190, 27)
        self.value = None
        self.color = (0.30, 0.38, 0.85) if rotation else (0.0, 0.58, 0.54)
        self.connect("draw", self.paint)

    def paint(self, widget, cr):
        mid = self.get_allocated_width() / 2
        y = self.get_allocated_height() / 2
        cr.set_source_rgb(.90, .93, .96)
        cr.rectangle(0, y-5, 2*mid, 10)
        cr.fill()
        if self.value:
            cr.set_source_rgb(*self.color)
            cr.rectangle(mid, y-5, mid * max(-1, min(1, self.value/350)), 10)
            cr.fill()
        cr.set_source_rgb(.45, .53, .61)
        for x in (0, mid/2, mid, mid*1.5, mid*2-1):
            h = 10 if x == mid else 3
            cr.rectangle(int(x), y-h, 1, h*2)
        cr.fill()


class Monitor(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="3D Space Mouse Monitor")
        self.set_icon_from_file(str(HERE / "mus.svg"))
        self.set_default_size(710, -1)
        self.set_position(Gtk.WindowPosition.CENTER)
        style = Gtk.CssProvider()
        style.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), style, 600)
        self.set_name("base")
        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=20)
        self.add(main)
        top = box(main)
        top.add(Gtk.Image.new_from_file_at_size(str(HERE / "mus.svg"), 48, 48)
                if hasattr(Gtk.Image, "new_from_file_at_size") else self.icon_widget())
        heading = box(top, True, expand=True)
        heading.set_spacing(2)
        title = label(heading, "", "title")
        title.set_markup('3D Space Mouse Monitor  '
                         '<span size="11pt" weight="normal" foreground="#526880">Rel. 1.0</span>')
        credit = label(heading, "Developed by Hans Leirvik · December 2026 · With assistance from ChatGPT", "credit")
        credit.set_tooltip_text("GPT-6.3 Astra")
        contact = label(heading, "", "credit")
        contact.set_markup('Contact: <a href="mailto:software@capiro.no">software@capiro.no</a>')
        contact.set_selectable(True)
        label(heading, "A Christmas gift to Onshape users on Linux.", "gift")
        raw = Gtk.RadioButton.new_with_label_from_widget(None, "Raw data")
        self.adjusted = Gtk.RadioButton.new_with_label_from_widget(raw, "Profile")
        raw.set_tooltip_text("Show unadjusted movement and physical button numbers.")
        self.adjusted.set_tooltip_text("Show sensitivity, dead zone and direction adjustments and assigned actions. "
                                       "Onshape uses these settings in either view.")
        for button in (raw, self.adjusted):
            button.set_mode(False)
            top.add(button)
        self.set_focus(raw)  # Keep GTK from selecting the contact text on startup.
        self.adjusted.connect("toggled", self.change_mode)
        reload_button = Gtk.Button.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON)
        reload_button.set_tooltip_text("Reload settings")
        reload_button.connect("clicked", self.reload)
        top.add(reload_button)
        self.error = label(main, "", "wait")
        self.error.set_no_show_all(True)
        self.error.set_line_wrap(True)
        status = box(main, True, "card")
        self.status = label(status, "Looking for device …", "wait")
        self.info = label(status, "", "muted")
        self.info.set_line_wrap(True)
        panel = box(main, True, "card")
        self.rows = []
        for i, axis in enumerate(("X", "Y", "Z", "Rx", "Ry", "Rz")):
            if i in (0, 3):
                head = box(panel)
                label(head, "Rotation" if i else "Translation", "section", True)
                label(head, "−350     /     0     /     +350", "muted")
            row = box(panel)
            label(row, axis, "number").set_width_chars(3)
            meter = Meter(i >= 3)
            row.pack_start(meter, True, True, 0)
            value = label(row, "—", "number")
            value.set_width_chars(6)
            value.set_xalign(1)
            self.rows.append((meter, value))
        keys = box(main, True, "card")
        self.buttons = label(keys, "Buttons    —", "section")
        self.buttons.set_line_wrap(True)
        self.buttons.set_max_width_chars(55)
        self.hint = label(keys, "", "muted")
        self.hint.set_max_width_chars(64)
        self.hint.set_line_wrap(True)
        foot = box(main)
        self.total = label(foot, "Valid reports    —", "muted", True)
        self.rate = label(foot, "—  HID/s", "muted")
        self.editor = None
        configure = Gtk.Button(label="Buttons…")
        configure.connect("clicked", self.edit_buttons)
        foot.add(configure)
        settings = Gtk.Button(label="Settings…")
        settings.connect("clicked", open_settings)
        foot.add(settings)
        setup = Gtk.Button(label="Onshape setup")
        setup.connect("clicked", open_setup)
        foot.add(setup)
        foot.add(assistance.help_button(self))
        self.axes = (C.c_int * 6)()
        self.mask = C.c_uint32()
        self.received = C.c_int()
        self.online = False
        self.retry = 0
        self.reload()
        self.tick()
        self.timer = GLib.timeout_add(34, self.tick)
        self.connect("destroy", lambda *_: GLib.source_remove(self.timer))

    def icon_widget(self):
        from gi.repository import GdkPixbuf
        pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(HERE / "mus.svg"), 48, 48, True)
        return Gtk.Image.new_from_pixbuf(pix)

    def edit_buttons(self, *_):
        self.editor = ButtonDialog(self)
        try:
            while self.editor.run() == Gtk.ResponseType.OK:
                try:
                    bm.save(self.editor.mapping())
                except (OSError, ValueError) as exc:
                    self.editor.notice.set_text(f"Cannot save settings: {exc}")
                    continue
                self.reload()
                if self.adjusted.get_sensitive():
                    self.adjusted.set_active(True)
                break
        finally:
            self.editor.destroy()
            self.editor = None

    def reload(self, *_):
        try:
            self.mapping = bm.load(lib, buf)
            ok = True
            self.error.set_text("")
        except (OSError, ValueError) as exc:
            ok = False
            self.error.set_text(str(exc))
        self.error.set_visible(not ok)
        if not ok:
            self.adjusted.get_group()[-1].set_active(True)
        self.adjusted.set_sensitive(ok)
        self.change_mode()

    def change_mode(self, *_):
        self.actions = {}
        if self.adjusted.get_active():
            self.actions = {i: bm.describe(a) for i, a in self.mapping.items() if a}
            mapping = "    ·    ".join(f"{i}  {a}" for i, a in self.actions.items())
            self.hint.set_text(mapping if len(mapping) <= 120 and mapping else
                               f"{len(self.actions)} buttons assigned. Choose Buttons… to see all actions.")
        else:
            self.hint.set_text("Showing HID button numbers. Select Profile to try button actions.")

    def render(self, valid):
        for i, (meter, label_value) in enumerate(self.rows):
            value = self.axes[i] if valid else None
            if meter.value != value:
                meter.value = value
                meter.queue_draw()
                label_value.set_text(str(value) if valid else "—")
        active = [f"{i} {self.actions.get(i, '')}".strip()
                  for i in range(1, 33) if self.mask.value & (1 << (i-1))]
        self.buttons.set_text("Buttons    " + (("   ·   ".join(active) or "None pressed") if valid else "—"))

    def tick(self):
        now = time.monotonic()
        if not self.online:
            if now < self.retry:
                return True
            self.online = lib.connect_mouse(*buf)
            self.info.set_text(message.value.decode())
            self.retry = now + 2
            if not self.online:
                self.status.set_text("Disconnected    ·    Retrying automatically")
                return True
            self.status.set_text("Device found    ·    Move the cap or press a button")
            self.count = self.packets = 0
            self.start = now
        n = lib.sample_mouse(self.adjusted.get_active(), self.axes, C.byref(self.mask),
                             C.byref(self.received), *buf)
        if n < 0:
            self.status.set_name("wait")
            self.status.set_text("Connection lost")
            self.info.set_text(message.value.decode())
            self.total.set_text("Valid reports    —")
            self.rate.set_text("—  HID/s")
            self.online = False
            self.retry = now + 2
            self.render(False)
            return True
        self.packets += self.received.value
        if n:
            if self.editor and self.editor.is_active():
                presses = lib.pressed_buttons()
                if presses:
                    self.editor.highlight(presses)
            self.count += n
            self.last = now
            self.total.set_text(f"Valid reports    {self.count}")
        if self.count:
            self.status.set_name("ok")
            self.status.set_text("●  Receiving data" if now-self.last < 1 else "●  Connected    ·    Idle")
            self.render(True)
        if now - self.start >= 1:
            self.rate.set_text(f"{self.packets/(now-self.start):.0f}  HID/s")
            self.start, self.packets = now, 0
        return True


def activate(app):
    existing = app.get_active_window()
    window = existing or Monitor(app)
    window.show_all()
    window.present()
    if not existing:
        GLib.idle_add(assistance.first_run, window)


if __name__ == "__main__":
    GLib.set_application_name("3D Space Mouse Monitor")
    app = Gtk.Application(application_id="org.spacemouse.linux.Monitor")
    app.connect("activate", activate)
    app.run()
