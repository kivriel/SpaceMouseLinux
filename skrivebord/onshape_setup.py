"""Guided setup for the local Onshape bridge. Never changes browser trust."""
from pathlib import Path
import re
import shutil
import subprocess
from gi.repository import Gtk, Gdk, GLib

ROOT = Path(__file__).resolve().parents[1]
UNIT = "spacemouselinux-onshape.service"
BRIDGE = ROOT / "onshape/bridge.py"
EXT = ROOT / "onshape/brave"
URL = "https://127.51.68.120:8181/"


BROWSERS = {
    "Brave": ("brave://extensions", ("brave-browser", "brave")),
    "Firefox": ("about:debugging#/runtime/this-firefox", ("firefox",)),
    "Chromium": ("chrome://extensions", ("chromium", "chromium-browser")),
}


def run(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=4, check=True).stdout.strip()


def session_id():
    value = run("systemctl", "--user", "show", UNIT, "-p", "InvocationID", "--value")
    return value if re.fullmatch("[a-f0-9]{32}", value) else None


def fingerprint(session):
    lines = run("journalctl", "--user", "-u", UNIT, "_SYSTEMD_INVOCATION_ID=" + session,
                "--no-pager", "-o", "cat", "--grep", "Fingerprint=|Listening on", "-n", "2")
    match = re.search(r"Fingerprint=([A-F0-9:]{95})", lines)
    if match and "Listening on 127.51.68.120 8181" in lines:
        return match.group(1)


class Setup(Gtk.Dialog):
    def __init__(self, parent):
        super().__init__(title="Onshape setup", transient_for=parent, modal=True)
        self.add_button("Close", Gtk.ResponseType.CLOSE)
        self.set_resizable(False)
        self.area = self.get_content_area()
        self.area.set_border_width(20)
        self.area.set_spacing(10)
        self.text("1   Start the local driver", True)
        self.status = self.text("Starting…")
        self.status.set_selectable(True)
        self.text("2   Add the browser extension", True)
        self.browser = Gtk.ComboBoxText()
        for name in BROWSERS:
            self.browser.append_text(name)
        self.area.add(self.browser)
        self.instructions = self.text("")
        self.instructions.set_selectable(True)
        row = Gtk.Box(spacing=8)
        self.area.add(row)
        self.page = Gtk.Button(label="Copy setup address")
        self.path = Gtk.Button()
        self.page.connect("clicked", lambda button: self.copy_path(button, self.address))
        self.path.connect("clicked", lambda button: self.copy_path(button, self.extension))
        row.add(self.page)
        row.add(self.path)
        self.text("In the file chooser, press Ctrl+L, then Ctrl+V and Enter.")
        self.text("3   Connect the browser", True)
        self.text("Open the address below in the browser you use for Onshape.\n"
                  "If warned, compare the certificate’s SHA-256 fingerprint with step 1.\n"
                  "Continue only if it matches. Then reload your Onshape document,\n"
                  "click the 3D view and move the cap.")
        self.link = Gtk.Button()
        self.link.connect("clicked", self.open_browser)
        self.link.set_sensitive(False)
        self.area.add(self.link)
        self.tip = self.text("")
        self.browser.connect("changed", self.select_browser)
        self.browser.set_active(0)
        self.text("The bridge keeps running when you close the monitor. Reopen setup\n"
                  "after signing in again. The Linux keyring can reuse the certificate.")
        self.timer = None
        self.connect("destroy", self.cleanup)
        self.show_all()
        self.start()

    def text(self, text, header=False):
        label = Gtk.Label(xalign=0)
        if header:
            label.set_markup("<b>" + GLib.markup_escape_text(text) + "</b>")
        else:
            label.set_text(text)
        self.area.add(label)
        return label

    def select_browser(self, combo):
        name = combo.get_active_text()
        self.address, self.commands = BROWSERS[name]
        firefox = name == "Firefox"
        self.extension = EXT / "manifest.json" if firefox else EXT
        self.page.set_label("Copy setup address")
        self.path.set_label("Copy manifest file path" if firefox else "Copy extension folder path")
        self.link.set_label(f"Open {URL} in {name}")
        steps = ("Choose Load Temporary Add-on and select manifest.json.\n"
                 "Repeat after each Firefox restart." if firefox else
                 "Enable Developer mode and choose Load unpacked.\n"
                 "Select the extension folder.")
        tips = {
            "Brave": "After checking the local page, press Ctrl+F5 in the model.\n"
                     "A local certificate warning can mark the page Not secure.\n"
                     "See Help → Troubleshooting before entering sensitive data.",
            "Firefox": "After loading the extension, press Ctrl+F5 in the model.\n"
                       "Widen the certificate window to see the full fingerprint.",
            "Chromium": "If blocked, open site settings for cad.onshape.com only.\n"
                        "Set Apps on your device to Allow. Press Ctrl+F5 in the model."
        }
        self.tip.set_text(tips[name])
        self.instructions.set_text(f"In {name}, open {self.address}\n{steps}")

    def open_browser(self, button):
        for command in self.commands:
            executable = shutil.which(command)
            if executable:
                try:
                    subprocess.Popen([executable, URL])
                    return
                except OSError:
                    continue
        button.set_label(f"Open manually in {self.browser.get_active_text()}: {URL}")

    def copy_path(self, button, path):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(str(path), -1)
        original = button.get_label()
        if original == "Copied":
            return
        button.set_label("Copied")

        def restore():
            if button.get_label() == "Copied":
                button.set_label(original)
            return False

        GLib.timeout_add(1500, restore)

    def start(self):
        try:
            if not session_id():
                run("systemd-run", "--user", "--collect", "--unit=" + UNIT,
                    "--property=RuntimeMaxSec=23h59min", "/usr/bin/python3", "-Bu", str(BRIDGE))
            self.attempts = 0
            self.timer = GLib.timeout_add(450, self.check)
        except (OSError, subprocess.SubprocessError):
            self.status.set_text("Could not start the driver. Check your Linux Mint user session.")

    def check(self):
        self.attempts += 1
        try:
            session = session_id()
            fp = session and fingerprint(session)
        except (OSError, subprocess.SubprocessError):
            fp = None
        if fp:
            try:
                mode = run("journalctl", "--user", "-u", UNIT, "_SYSTEMD_INVOCATION_ID=" + session,
                           "--no-pager", "-o", "cat", "--grep", "Certificate storage:", "-n", "1")
            except (OSError, subprocess.SubprocessError):
                mode = ""
            storage = "Linux keyring" if mode.endswith("keyring") else "This session only"
            self.status.set_text(f"Running   ·   {storage}   ·   Certificate SHA-256\n" + fp[:48] + "\n" + fp[48:])
            self.link.set_sensitive(True)
        elif self.attempts < 60:
            return True
        else:
            self.status.set_text("Bridge unavailable. Check for another driver on port 8181.\n"
                                 "Do not accept a certificate without a matching fingerprint.")
        self.timer = None
        return False

    def cleanup(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)


def open_setup(button):
    dialog = Setup(button.get_toplevel())
    dialog.run()
    dialog.destroy()
