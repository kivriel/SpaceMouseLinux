"""First-run setup, local connection checks and offline help."""
import hashlib
import http.client
import json
import ssl
import subprocess

from gi.repository import GdkPixbuf, Gtk, GLib

import button_map as bm
import onshape_setup as setup

INSTALLED = not (bm.ROOT / "INSTALL.md").is_file()
DOCS = bm.ROOT.parents[1] / "share/doc/spacemouse3d" if INSTALLED else bm.ROOT
GUIDE = (DOCS if INSTALLED else bm.ROOT / "build") / "INSTALL.html"
PROGRESS = bm.SETTINGS.parent / "setup-progress.json"
STEPS = ("Welcome", "Check your SpaceMouse", "Connect your browser", "Test a model")
DONE = len(STEPS)


def show_guide(window, section=""):
    path = GUIDE if GUIDE.is_file() else DOCS / "INSTALL.md"
    uri = path.as_uri() + ("#" + section if section and path == GUIDE else "")
    try:
        Gtk.show_uri_on_window(window, uri, 0)
    except GLib.Error:
        error = Gtk.MessageDialog(transient_for=window, modal=True, buttons=Gtk.ButtonsType.CLOSE,
                                  text="Open the installation guide in your browser.")
        error.format_secondary_text(str(path))
        error.run()
        error.destroy()


def status():
    """Compare the live certificate with the running service before reading status."""
    session = setup.session_id()
    expected = session and setup.fingerprint(session)
    if not expected:
        raise ValueError("Open Onshape setup and wait for Running.")
    host, port = "127.51.68.120", 8181
    pem = ssl.get_server_certificate((host, port), timeout=2)
    digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()
    if digest != expected.replace(":", "").lower():
        raise ValueError("Certificate mismatch. Stop and check Onshape setup.")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=pem)
    conn = http.client.HTTPSConnection(host, port, timeout=2, context=context)
    try:
        conn.request("GET", "/")
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("The driver did not return a status page.")
        return json.loads(response.read(4096))
    finally:
        conn.close()


def check_message(data):
    if not data["device"]:
        return "Plug in the SpaceMouse and try again."
    if not data["clients"]:
        return "Driver connected. Open a model and press Ctrl+F5. See Troubleshooting if it stays disconnected."
    if not data["frames"]:
        return "Onshape connected. Click the model, move the cap and check again."
    return f"Onshape connected. Camera updates confirmed across active connections: {data['frames']}."


def progress():
    if INSTALLED:
        try:
            step = json.loads(PROGRESS.read_text())["step"]
            if type(step) is int and 0 <= step <= DONE:
                return step
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return 0


def remember(step):
    if INSTALLED:
        PROGRESS.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        GLib.file_set_contents(str(PROGRESS), json.dumps({"step": step}).encode())


class Assistant(Gtk.Dialog):
    def __init__(self, window, step=0):
        super().__init__(title="3D SpaceMouse Linux · Setup assistant", transient_for=window, modal=True)
        self.monitor = window
        self.step = step
        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        self.skip = self.add_button("Skip setup", Gtk.ResponseType.REJECT)
        self.back = self.add_button("Back", Gtk.ResponseType.APPLY)
        self.next = self.add_button("Next", Gtk.ResponseType.OK)
        area = self.get_content_area()
        area.set_border_width(18)
        area.set_spacing(12)
        self.title = Gtk.Label(xalign=0)
        area.add(self.title)
        self.pages = Gtk.Stack()
        area.add(self.pages)
        self.page("Welcome! I built this driver for Onshape users on Linux. I hope it works as well "
                  "for you as it does for me.\n\nHans Leirvik · Norway · December 2026")
        photos = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        for name in ("top", "base"):
            path = DOCS / "docs" / f"spacemouse-pro-{name}.jpg"
            pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 210, 135, True)
            photos.add(Gtk.Image.new_from_pixbuf(pix))
        self.page_box.add(photos)
        self.page("Connect a wired SpaceMouse Pro (046d:c62b). Move the cap or press a button. "
                  "If it is missing, reconnect the USB cable after installation.")
        self.device = self.message()
        self.page("Open Onshape setup. Wait for Running, choose your browser and follow the steps "
                  "for the extension and local certificate. Close that dialog when you are ready.")
        self.action("Onshape setup", setup.open_setup)
        self.message("Verify the fingerprint for 127.51.68.120:8181 only. Never bypass a warning "
                     "for cad.onshape.com. See Troubleshooting for Brave and Chromium.")
        self.page("Open a model in Onshape, press Ctrl+F5, click the 3D view and move the cap. "
                  "Return here to check the connection. The check covers all connected browsers.")
        self.action("Check connection", self.check)
        self.result = self.message()
        self.message("Use Settings → Sensitivity to adjust movement. Reopen this assistant from Help.")
        self.notice = self.message(area=area)
        guide = Gtk.Button(label="Installation guide")
        guide.connect("clicked", lambda *_: show_guide(self))
        area.add(guide)
        self.show_all()
        self.display()
        timer = GLib.timeout_add(350, self.device_status)
        self.connect("destroy", lambda *_: GLib.source_remove(timer))

    def page(self, text):
        self.page_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.pages.add_named(self.page_box, str(len(self.pages.get_children())))
        self.message(text)

    def message(self, text="", area=None):
        label = Gtk.Label(label=text, xalign=0, wrap=True, width_chars=52, max_width_chars=58)
        (area if area is not None else self.page_box).add(label)
        return label

    def action(self, title, callback):
        button = Gtk.Button(label=title)
        button.connect("clicked", callback)
        self.page_box.add(button)

    def device_status(self):
        if self.monitor.online:
            self.device.set_text(f"Device connected · Reports received: {self.monitor.count}")
        else:
            self.device.set_text("Waiting for the SpaceMouse…")
        return True

    def check(self, *_):
        try:
            self.result.set_text(check_message(status()))
        except (OSError, subprocess.SubprocessError, http.client.HTTPException, KeyError, TypeError):
            self.result.set_text("Cannot read the local service. Open Onshape setup and check Running.")
        except ValueError as exc:
            self.result.set_text(str(exc))

    def display(self):
        self.pages.set_visible_child_name(str(self.step))
        self.title.set_markup(f"<b>{self.step + 1} of {DONE}    {STEPS[self.step]}</b>")
        self.back.set_sensitive(self.step > 0)
        self.next.set_label("Finish" if self.step == DONE - 1 else "Next")
        self.device_status()


def launch(window, step=0):
    dialog = Assistant(window, step)
    try:
        while True:
            response = dialog.run()
            if response == Gtk.ResponseType.OK:
                dialog.step += 1
            elif response == Gtk.ResponseType.APPLY:
                dialog.step = max(0, dialog.step - 1)
            elif response == Gtk.ResponseType.REJECT:
                dialog.step = DONE
            else:
                break
            try:
                remember(dialog.step)
            except (GLib.Error, OSError):
                dialog.notice.set_text("Could not save progress. Setup may open again next time.")
            if dialog.step == DONE:
                break
            dialog.display()
    finally:
        dialog.destroy()


def first_run(window):
    step = progress()
    if INSTALLED and step < DONE and window.get_visible():
        launch(window, step)
    return False


def about(window):
    dialog = Gtk.AboutDialog(transient_for=window, modal=True, program_name="3D SpaceMouse Linux",
                             version="1.0", copyright="© 2026 Hans Leirvik · Norway",
                             comments="Developed by Hans Leirvik with assistance from ChatGPT.\n"
                                      "Free and open source · Provided without warranty.",
                             website="mailto:software@capiro.no", website_label="software@capiro.no")
    dialog.set_license((DOCS / "LICENSE").read_text())
    dialog.run()
    dialog.destroy()


def help_button(window):
    button = Gtk.MenuButton(label="Help")
    menu = Gtk.Menu()
    for title, callback in (("Setup assistant", launch), ("Installation guide", show_guide),
                            ("Troubleshooting", lambda w: show_guide(w, "troubleshooting")),
                            ("About", about)):
        item = Gtk.MenuItem(label=title)
        item.connect("activate", lambda _, action=callback: action(window))
        menu.append(item)
    menu.show_all()
    button.set_popup(menu)
    return button
