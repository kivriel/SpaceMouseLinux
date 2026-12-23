from gi.repository import Gtk, Gdk, Pango
import button_map as bm


GROUPS = {
    "Navigation": ("fit", "selection", "zoom_in", "zoom_out", "reset", "precision", "pause"),
    "Standard Views": bm.VIEWS,
    "Rotation": tuple(bm.ROTATIONS),
    "Axis Control": ("translate", "rotate", *bm.AXES),
    "Projection": ("perspective", "orthographic"),
    "Onshape Commands": tuple(bm.KEYS),
    "Keyboard Shortcuts": tuple(bm.MODIFIERS),
}

HELP = {
    "": "This button has no assigned action.",
    "fit": "Fit the whole model in the view without changing the viewing angle.",
    "zoom_in": "Zoom in one step each time you press the button.",
    "zoom_out": "Zoom out one step each time you press the button.",
    "left90": "Roll the view 90° counterclockwise.",
    "right90": "Roll the view 90° clockwise.",
    "precision": "Hold to reduce movement sensitivity to 25%.",
    "pause": "Hold to stop cap movement. Release to resume navigation.",
    "translate": "Hold to pan and zoom without rotating the model.",
    "rotate": "Hold to rotate the model without panning or zooming.",
}


HELP.update({
    "selection":"Frame the selected geometry, keeping the viewing angle.",
    "reset":"Return to the front view and fit the entire model.",
    "pan":"Hold to pan without zooming or rotating.",
    "zoom":"Hold to zoom without panning or rotating.",
    "perspective":"Request perspective projection in Onshape.",
    "orthographic":"Request parallel projection in Onshape.",
    "window":"Start Zoom to Window, then drag a rectangle in Onshape.",
    "shortcuts":"Show the Onshape keyboard shortcuts.",
    "delete":"Delete the selected items. This can change your model.",
    "undo":"Undo the last Onshape edit.",
    "redo":"Redo an Onshape edit.",
    "escape":"Cancel the active Onshape tool.",
})
for key in bm.VIEWS:
    HELP[key] = f"Show the {key} view and fit the model."
for key in bm.ROTATIONS:
    HELP[key] = f"{bm.ACTIONS[key]} in the current view."
for axis in "xyz":
    HELP["lock_"+axis] = f"Hold to suppress translation along the {axis.upper()} axis."
for key, name in bm.MODIFIERS.items():
    HELP[key] = f"Hold {name} for shortcuts sent by the Onshape extension."


class Recorder(Gtk.Dialog):
    def __init__(self, parent, limit):
        super().__init__(title="Record shortcut" if limit == 1 else "Custom command",
                         transient_for=parent, modal=True)
        self.limit = limit
        self.steps = []
        self.held = set()
        area = self.get_content_area()
        area.set_border_width(18)
        area.set_spacing(12)
        area.add(Gtk.Label(label="Press a key combination." if limit == 1 else
                           "Press up to four shortcuts in order. Click Clear to start again."))
        self.preview = Gtk.Label(label="Waiting for a key…")
        area.add(self.preview)
        area.add(Gtk.Label(label="Only the focused Onshape page receives these shortcuts."))
        clear = Gtk.Button(label="Clear")
        clear.connect("clicked", self.clear)
        area.add(clear)
        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        self.accept = self.add_button("Use shortcut", Gtk.ResponseType.OK)
        self.clear()
        self.connect("key-press-event", self.record)
        self.connect("key-release-event", self.release)
        self.show_all()

    def clear(self, *_):
        self.steps.clear()
        self.preview.set_text("Waiting for a key…")
        self.accept.set_sensitive(False)

    def release(self, _, event):
        self.held.discard(event.hardware_keycode)

    def record(self, _, event):
        if event.is_modifier or event.hardware_keycode in self.held:
            return True
        self.held.add(event.hardware_keycode)
        name = Gdk.keyval_name(event.keyval) or ""
        if len(name) == 1:
            name = name.upper()
        name = {"space":"Space","question":"slash","plus":"equal"}.get(name,name)
        mods = ((Gdk.ModifierType.CONTROL_MASK,"Ctrl+"),
                (Gdk.ModifierType.SHIFT_MASK,"Shift+"),(Gdk.ModifierType.MOD1_MASK,"Alt+"))
        chord = "".join(label for mask,label in mods if event.state & mask) + name
        if not bm.CHORD.fullmatch(chord):
            self.preview.set_text("Unsupported key. Try a letter, number or function key.")
            self.accept.set_sensitive(False)
            return True
        if self.limit == 1:
            self.steps.clear()
        if len(self.steps) < self.limit:
            self.steps.append(chord)
        self.preview.set_text(" → ".join(self.steps))
        self.accept.set_sensitive(True)
        return True


class ActionMenu(Gtk.MenuButton):
    """Display one action and keep its menu path marked, even on re-selection."""

    def __init__(self, button_id, hint):
        super().__init__()
        self.button_id = button_id
        self.hint = hint
        self.items = {}
        self.groups = {}
        self.action = None
        self.subgroups = {}
        self.recorders = {}
        row = Gtk.Box(spacing=8)
        self.caption = Gtk.Label(xalign=0)
        width = max(self.caption.create_pango_layout(label).get_pixel_size()[0]
                    for label in bm.ACTIONS.values())
        self.caption.set_ellipsize(Pango.EllipsizeMode.END)
        self.caption.set_size_request(width + 4, -1)
        row.pack_start(self.caption, True, True, 0)
        row.add(Gtk.Image.new_from_icon_name("pan-down-symbolic", Gtk.IconSize.MENU))
        self.add(row)
        popup = Gtk.Menu()
        self.add_action(popup, "")
        popup.append(Gtk.SeparatorMenuItem())
        for title, keys in GROUPS.items():
            parent = Gtk.MenuItem(label=title)
            submenu = Gtk.Menu()
            if title == "Rotation":
                for direction, text in bm.DIRECTIONS.items():
                    group = Gtk.MenuItem(label=text)
                    angles = Gtk.Menu()
                    for angle in bm.ANGLES:
                        self.add_action(angles, direction+str(angle))
                    group.set_submenu(angles)
                    group.connect("select", self.clear_hint)
                    self.subgroups[direction] = group
                    submenu.append(group)
            else:
                for key in keys:
                    self.add_action(submenu, key)
            if title == "Keyboard Shortcuts":
                self.add_recorder(submenu, 1, "Record shortcut…")
            parent.set_submenu(submenu)
            parent.connect("select", self.clear_hint)
            self.groups[title] = parent
            popup.append(parent)
        custom_menu = Gtk.Menu()
        self.custom_group = Gtk.MenuItem(label="Custom Commands")
        self.custom_group.set_submenu(custom_menu)
        self.add_recorder(custom_menu, 4, "Record sequence…")
        popup.append(self.custom_group)
        popup.connect("deactivate", self.clear_hint)
        popup.show_all()
        self.set_popup(popup)

    def add_recorder(self, menu, limit, text):
        item = Gtk.MenuItem(label=text)
        item.connect("activate", self.capture, limit)
        tip = "Record a shortcut for Onshape." if limit == 1 else "Record up to four Onshape shortcuts."
        item.set_tooltip_text(tip)
        item.connect("select", lambda _: self.hint.set_text(tip))
        menu.append(item)
        self.recorders[limit] = (item, text)

    def capture(self, item, limit):
        dialog = Recorder(self.get_toplevel(), limit)
        try:
            if dialog.run() == Gtk.ResponseType.OK:
                self.choose("keys:" + ",".join(dialog.steps))
        finally:
            dialog.destroy()

    def add_action(self, menu, key):
        item = Gtk.CheckMenuItem(label=bm.ACTIONS[key])
        item.set_tooltip_text(HELP[key])
        item.connect("select", lambda _: self.hint.set_text(HELP[key]))
        handler = item.connect("activate", lambda _: self.choose(key))
        self.items[key] = item, handler
        menu.append(item)

    def clear_hint(self, *_):
        self.hint.set_text("Changes apply to the monitor and Onshape after saving.")

    def choose(self, key):
        self.action = key
        description = bm.describe(key)
        self.caption.set_text(description)
        self.set_tooltip_text(HELP.get(key, "Send to Onshape: " + description))
        self.get_accessible().set_name(f"Button {self.button_id}, {description}")
        custom = bm.custom(key)
        sequence = custom and "," in key
        for title, parent in self.groups.items():
            marked = key in GROUPS[title] or (title == "Keyboard Shortcuts" and custom and not sequence)
            parent.set_label(("✓  " if marked else "") + title)
        self.custom_group.set_label(("✓  " if sequence else "") + "Custom Commands")
        for count, (item, text) in self.recorders.items():
            item.set_label(("✓  " if custom and sequence == (count == 4) else "") + text)
        for d, item in self.subgroups.items():
            marked = key in bm.ROTATIONS and bm.ROTATIONS[key][0] == d
            item.set_label(("✓  " if marked else "") + bm.DIRECTIONS[d])
        for name, (item, handler) in self.items.items():
            # GTK also emits activate when a check mark is set in code.
            with item.handler_block(handler):
                item.set_active(key == name)


class ButtonDialog(Gtk.Dialog):
    def __init__(self, parent):
        super().__init__(title="SpaceMouse buttons", transient_for=parent, modal=True)
        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        save = self.add_button("Save changes", Gtk.ResponseType.OK)
        save.get_style_context().add_class("suggested-action")
        area = self.get_content_area()
        area.set_border_width(18)
        area.set_spacing(12)
        self.notice = Gtk.Label(xalign=0)
        self.notice.set_markup("<b>Press a SpaceMouse button to highlight it.</b>")
        area.add(self.notice)
        grid = Gtk.Grid(column_spacing=12, row_spacing=7)
        area.add(grid)
        self.hint = Gtk.Label(xalign=0)
        self.hint.set_text("Changes apply to the monitor and Onshape after saving.")
        self.rows = {}
        for index, i in enumerate(bm.IDS):
            col, row = divmod(index, 8)
            tag = Gtk.Label(xalign=0)
            tag.set_width_chars(13)
            choice = ActionMenu(i, self.hint)
            grid.attach(tag, 2*col, row, 1, 1)
            grid.attach(choice, 2*col+1, row, 1, 1)
            self.rows[i] = tag, choice
        self.highlight(0)
        area.add(Gtk.Separator())
        reset = Gtk.Button(label="Restore defaults")
        reset.connect("clicked", self.reset)
        bottom = Gtk.Box(spacing=10)
        bottom.pack_start(self.hint, True, True, 0)
        bottom.add(reset)
        area.add(bottom)
        try:
            self.fill(bm.read())
        except (OSError, ValueError):
            self.reset()
            self.notice.set_text("Settings unreadable. Save to replace them with the choices below.")
        self.show_all()

    def fill(self, mapping):
        for i, (_, choice) in self.rows.items():
            choice.choose(mapping[i])

    def reset(self, *_):
        self.fill(bm.defaults())
        self.notice.set_text("Default assignments selected. Save to apply or cancel to keep your settings.")

    def highlight(self, presses):
        for i, (tag, choice) in self.rows.items():
            name = f"HID {i}" + (" · FIT" if i == 2 else "")
            if presses & (1 << (i-1)):
                tag.set_markup(f'<b>▶ {name}</b>')
                self.notice.set_markup(f"<b>Button {i} detected</b>   ·   Choose an action in the marked row.")
            else:
                tag.set_text("    " + name)

    def mapping(self):
        return {i: choice.action for i, (_, choice) in self.rows.items()}
