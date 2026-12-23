#!/usr/bin/python3
"""Local, single-user 3D Space Mouse Linux bridge for the Onshape 3D mouse API."""
import ctypes as C
import json
import math
from itertools import product
from pathlib import Path
import secrets
import sys
import subprocess
import time

import gi
gi.require_version("Soup", "3.0")
from gi.repository import Gio, GLib, Soup
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skrivebord"))
import button_map as bm

HOST = "127.51.68.120"
ORIGIN = "https://cad.onshape.com"
PORT = 8181
clients = set()
key_clients = set()


def shortcuts(mapping, pressed, held):
    mods = [bm.MODIFIERS[a] for i, a in mapping.items()
            if a in bm.MODIFIERS and held & (1 << (i-1))]
    for i, action in mapping.items():
        if not pressed & (1 << (i-1)):
            continue
        if bm.custom(action):
            return {"steps":action[5:].split(","), "mods":mods}
        if action in bm.KEYS:
            return {"steps":[bm.KEYS[action]], "mods":mods}
    return None


focused = None


class Mouse:
    def __init__(self):
        self.lib = C.CDLL(str(ROOT / "build/skrivebord/libmonitor.so"))
        self.message = C.create_string_buffer(512)
        self.buf = self.message, C.c_size_t(len(self.message))
        self.lib.connect_mouse.restype = self.lib.load_profile.restype = C.c_bool
        self.lib.pressed_buttons.restype = C.c_uint32
        self.revision = bm.revision()
        self.mapping = bm.load(self.lib, self.buf)
        self.next_check = 0
        self.values = (C.c_int * 6)()
        self.online = False
        self.retry = self.last = self.count = 0

    def sample(self, now):
        if now >= self.next_check:
            self.next_check = now + .25
            try:
                stamp = bm.revision()
                if stamp != self.revision:
                    self.mapping = bm.load(self.lib, self.buf)
                    self.revision = stamp
                    print("Button assignments updated")
            except (OSError, ValueError) as exc:
                self.next_check = now + 5
                print("Keeping last valid button assignments:", exc)
        if not self.online and now >= self.retry:
            self.online = self.lib.connect_mouse(*self.buf)
            self.retry = now + 2
            if self.online:
                print("Device:", self.message.value.decode())
        if self.online:
            held = C.c_uint32()
            n = self.lib.sample_mouse(C.c_bool(True), self.values, C.byref(held),
                                      C.byref(C.c_int()), *self.buf)
            if n < 0:
                self.online = False
                self.last = 0
                print("Device disconnected")
            elif n:
                pressed = self.lib.pressed_buttons()
                if pressed and focused is not None and focused.topic:
                    event = shortcuts(self.mapping, pressed, held.value)
                    if event:
                        for ws in list(key_clients):
                            if ws.get_state() == Soup.WebsocketState.OPEN:
                                ws.send_text(json.dumps(event))
                    for i, action in self.mapping.items():
                        if action in bm.ON_PRESS and pressed & (1 << (i-1)):
                            focused.pending_action = action
                            print("Requested:", action)
                            break
                self.count += n
                self.last = now
                return np.array(self.values, dtype=float) / 350
        return None


def camera(pose, bounds, pivot, axes, dt):
    """Update a column-major camera-to-world transform in camera coordinates."""
    m = np.array(pose, dtype=float).reshape((4, 4), order="F")
    center = np.array(pivot, dtype=float).reshape(3)
    if not np.isfinite(m).all() or not np.isfinite(center).all():
        raise ValueError("Invalid camera")
    basis = m[:3, :3]
    offset = m[:3, 3] - center
    x, y, z, rx, ry, rz = axes
    a, b, c = np.array([-rx, rz, -ry]) * dt * 1.8
    skew = np.array([[0, -c, b], [c, 0, -a], [-b, a, 0]])
    # Cayley transform keeps the basis orthogonal over repeated frames.
    turn = np.linalg.solve(np.eye(3) - skew/2, np.eye(3) + skew/2)
    moved = basis @ turn
    eye = center + moved @ np.linalg.solve(basis, offset)
    scale = math.exp(-1.6 * y * dt)
    depth = max(abs(offset @ basis[:, 2]), 1e-5)
    extent = None
    if bounds is None:
        span = depth
        eye += basis[:, 2] * depth * (scale - 1)
    else:
        extent = np.array(bounds, dtype=float).reshape(6)
        span = abs(extent[4] - extent[1])
        if span <= 0 or not np.isfinite(extent).all():
            raise ValueError("Invalid extents")
        if y and 1e-9 < span * scale < 1e9:
            for i in (0, 1):
                mid = (extent[i] + extent[i+3])/2
                extent[[i, i+3]] = mid + (extent[[i, i+3]] - mid) * scale
    m[:3, 3] = eye + span * dt * 0.8 * (-x * basis[:, 0] + z * basis[:, 1])
    m[:3, :3] = moved
    return m.flatten(order="F").tolist(), None if extent is None else extent.tolist()


def fit_camera(values):
    """Frame the projected model bounds while keeping the current orientation."""
    m = np.array(values["view.affine"], float).reshape(4, 4, order="F")
    lo, hi = np.array(values["model.extents"], float).reshape(2, 3)
    if not np.isfinite([lo, hi]).all() or np.any(hi < lo) or np.all(hi == lo):
        raise ValueError("Missing model bounds")
    basis = m[:3, :3]
    if not np.isfinite(m).all() or not np.allclose(basis.T @ basis, np.eye(3), atol=.001):
        raise ValueError("Invalid view basis")
    center = (lo + hi) / 2
    corners = (np.array(list(product(*zip(lo, hi)))) - center) @ basis
    half = np.max(np.abs(corners), axis=0)
    ext = None
    if values["view.perspective"]:
        # The closest corner on either screen axis determines the dolly distance.
        f = values.get("view.frustum")
        if f is None:
            slope = np.full(2, math.tan(math.pi / 8))
        else:
            left, right, bottom, top, near, _ = np.asarray(f, float).reshape(6)
            if not near:
                raise ValueError("Invalid near plane")
            slope = np.array([min(-left, right), min(-bottom, top)]) / abs(near)
        if not np.isfinite(slope).all() or np.min(slope) <= 0:
            raise ValueError("Invalid frustum")
        depth = np.max(corners[:, 2:3] + 1.08 * np.abs(corners[:, :2]) / slope)
        depth = max(depth, half[2] * 1.08)
    else:
        ext = np.array(values["view.extents"], float).reshape(6)
        size = ext[3:5] - ext[:2]
        if not np.isfinite(ext).all() or np.min(size) <= 0:
            raise ValueError("Invalid view bounds")
        scale = max(half[:2] / size) * 1.08
        if scale <= 0:
            raise ValueError("Empty projection")
        ext[:2], ext[3:5] = -size * scale, size * scale
        ext = ext.tolist()
        depth = max((m[:3, 3] - center) @ basis[:, 2], half[2] * 1.08)
    m[:3, 3] = center + depth * basis[:, 2]
    if not np.isfinite(m).all():
        raise ValueError("Invalid fit")
    return m.flatten(order="F").tolist(), ext


def turn(axis, degrees):
    a = math.radians(degrees)
    c, s = round(math.cos(a), 15), round(math.sin(a), 15)
    result = np.eye(3)
    i, j = (axis+1)%3, (axis+2)%3
    result[i,i] = result[j,j] = c
    result[i,j], result[j,i] = -s, s
    return result


def standard_view(values, name):
    # Onshape supplies the document's front orientation, including its up axis.
    front = np.array(values["views.front"], float).reshape(4,4,order="F")
    yaw, pitch = {"front":(0,0), "back":(180,0), "left":(-90,0), "right":(90,0),
                  "top":(0,-90), "bottom":(0,90), "isometric":(45,-35.26438968),
                  "dimetric":(45,-20), "trimetric":(30,-20)}[name]
    front[:3,:3] = front[:3,:3] @ turn(1,yaw) @ turn(0,pitch)
    return fit_camera({**values, "view.affine":front.flatten(order="F")})


def button_camera(values, action):
    if action in bm.VIEWS or action == "reset":
        return standard_view(values, "front" if action == "reset" else action)
    if action == "selection":
        if values.get("selection.empty"):
            raise ValueError("Nothing selected")
        return fit_camera({**values, "model.extents":values["selection.extents"]})
    if action == "fit":
        return fit_camera(values)
    m = np.array(values["view.affine"], float).reshape(4, 4, order="F")
    if not np.isfinite(m).all():
        raise ValueError("Invalid pose")
    ext = None
    if action in bm.ROTATIONS:
        direction, angle = bm.ROTATIONS[action]
        if direction in ("left","right"):
            m[:3,:3] = m[:3,:3] @ turn(2, -angle if direction == "left" else angle)
        else:
            pivot = values.get("pivot.position")
            if pivot is None:
                pivot = np.mean(np.array(values["model.extents"]).reshape(2,3),axis=0)
            point = np.asarray(pivot, float).reshape(3)
            basis = m[:3,:3].copy()
            m[:3,:3] = basis @ turn(0, angle if direction == "up" else -angle)
            m[:3,3] = point + m[:3,:3] @ basis.T @ (m[:3,3]-point)
    elif action in ("zoom_in", "zoom_out"):
        factor = .8 if action == "zoom_in" else 1.25
        if values["view.perspective"]:
            pivot = values.get("pivot.position")
            if pivot is None:
                pivot = np.mean(np.asarray(values["model.extents"]).reshape(2, 3), axis=0)
            m[:3, 3] += (1-factor) * (np.asarray(pivot).reshape(3) - m[:3, 3])
        else:
            rect = np.array(values["view.extents"], float).reshape(6)
            half = (rect[3:5] - rect[:2]) * factor / 2
            if not np.isfinite(rect).all() or min(half) < 1e-9 or max(half) > 1e9:
                raise ValueError("Invalid zoom range")
            mid = (rect[3:5] + rect[:2]) / 2
            rect[:2], rect[3:5] = mid-half, mid+half
            ext = rect.tolist()
    else:
        raise ValueError("Unknown view action")
    if not np.isfinite(m).all():
        raise ValueError("Invalid camera result")
    return m.flatten(order="F").tolist(), ext


class Session:
    def __init__(self, ws):
        self.ws = ws
        self.prefix = {}
        self.topic = None
        self.seq = self.frames = 0
        self.pending = {}
        self.active = self.busy = self.pending_action = False
        self.pose = None
        self.last = self.deadline = 0
        ws.connect("message", self.message)
        ws.connect("closed", self.close)
        self.send([0, secrets.token_hex(8), 1, "Nl-Proxy v1.4.0 (3D Space Mouse Linux)"])

    def close(self, *_):
        global focused
        clients.discard(self)
        if focused is self:
            focused = None
        print("Disconnected, camera frames acknowledged:", self.frames)

    def send(self, data):
        self.ws.send_text(json.dumps(data, allow_nan=False))

    def expand(self, name):
        key, sep, rest = name.partition(":")
        return self.prefix[key] + rest if sep and key in self.prefix else name

    def message(self, ws, kind, payload):
        global focused
        try:
            msg = json.loads(payload.get_data())
            op = msg[0]
            if op == 1:
                self.prefix[msg[1]] = msg[2]
            elif op == 2:
                uri = self.expand(msg[2])
                result = {}
                if uri.endswith("create"):
                    if msg[3].endswith("3dmouse"):
                        result = {"connexion": "mouse0"}
                    elif msg[3].endswith("3dcontroller"):
                        result = {"instance": "controller0"}
                        print("Controller created")
                elif uri.endswith("update") and isinstance(msg[-1], dict) and "focus" in msg[-1]:
                    if msg[-1]["focus"] is True:
                        if focused is not None and focused is not self:
                            focused.pending_action = False
                        focused = self
                    elif focused is self:
                        self.pending_action = False
                        focused = None
                    print("Focus:", focused is self)
                elif uri.endswith("delete"):
                    self.topic = None
                self.send([3, msg[1], result])
            elif op == 5 and msg[1].endswith("3dcontroller/controller0"):
                self.topic = self.expand(msg[1])
                print("Subscribed")
            elif op == 6:
                self.topic = None
            elif op in (3, 4):
                callback = self.pending.pop(msg[1], None)
                if callback and op == 4:
                    self.action_failed = True
                if callback and op == 4 and self.active:
                    print("Camera update rejected")
                    self.ws.close(1011, "Camera update rejected")
                    return
                if callback:
                    callback(msg[2] if op == 3 else None)
        except (ValueError, TypeError, IndexError, KeyError, AttributeError, np.linalg.LinAlgError) as exc:
            print("Protocol error:", type(exc).__name__)
            ws.close(1002, "Invalid response")

    def batch(self, requests, done):
        self.deadline = time.monotonic() + 2
        self.busy = True
        results = {}
        def receive(key, value):
            results[key] = value
            if len(results) == len(requests):
                self.busy = False
                done(results)
        for key, args in requests.items():
            self.seq += 1
            ident = str(self.seq)
            self.pending[ident] = lambda value, k=key: receive(k, value)
            call = [2, ident, "self:update", "", *args] if args else [2, ident, "self:read", "", key]
            self.send([8, self.topic, call])

    def begin(self, values):
        self.pose = values["view.affine"]
        if self.pose is None:
            raise ValueError("Missing view")
        self.bounds = None if values["view.perspective"] else values["view.extents"]
        self.pivot = values["pivot.position"]
        if self.pivot is None:
            self.pivot = np.mean(np.array(values["model.extents"]).reshape(2,3), axis=0)
        self.last = time.monotonic()
        if focused is self and self.topic:
            self.active = True
            self.batch({"motion": ["motion", True]}, lambda _: None)

    def apply_action(self, values, action):
        if focused is not self or not self.topic:
            return
        try:
            pose, ext = button_camera(values, action)
        except (ValueError, TypeError, KeyError):
            print("Skipped invalid view:", action)
            return
        changes = {"motion": ["motion", True], "start": ["transaction", self.seq+1]}
        if ext is not None:
            changes["zoom"] = ["view.extents", ext]
        changes.update(pose=["view.affine", pose], end=["transaction", 0], stop=["motion", False])
        self.action_failed = False
        self.batch(changes, lambda _: print(action, "rejected" if self.action_failed else "acknowledged"))

    def tick(self, now, axes):
        if self.busy:
            if now > self.deadline:
                self.ws.close(1011, "Camera timeout")
            return
        if not self.topic:
            return
        if self.pending_action and focused is self and not self.active:
            action, self.pending_action = self.pending_action, False
            if action in ("perspective", "orthographic"):
                self.action_failed = False
                self.batch({"projection":["view.perspective",action=="perspective"]},
                           lambda _: print(action, "rejected" if self.action_failed else "acknowledged"))
                return
            names = ["view.affine"]
            if action in (*bm.VIEWS, "fit", "selection", "reset"):
                names += ["model.extents", "view.perspective", "view.extents", "view.frustum"]
                if action in bm.VIEWS or action == "reset":
                    names.append("views.front")
                if action == "selection":
                    names += ["selection.empty", "selection.extents"]
            elif action in bm.ROTATIONS and action.startswith(("up", "down")):
                names += ["pivot.position", "model.extents"]
            elif action in ("zoom_in", "zoom_out"):
                names += ["model.extents", "view.perspective", "view.extents", "pivot.position"]
            self.batch({k: [] for k in names}, lambda values: self.apply_action(values, action))
            return
        if self.pending_action or focused is not self or axes is None or not np.any(axes):
            if self.active:
                self.active = False
                self.batch({"motion": ["motion", False]}, lambda _: None)
                print("Stopped, camera frames acknowledged:", self.frames)
            return
        if not self.active:
            names = ("view.affine","view.perspective","view.extents","pivot.position","model.extents")
            self.batch({k: [] for k in names}, self.begin)
            return
        dt = min(now - self.last, .05)
        self.last = now
        self.pose, self.bounds = camera(self.pose, self.bounds, self.pivot, axes, dt)
        changes = {"start": ["transaction", self.seq + 1]}
        if self.bounds is not None and axes[1]:
            changes["zoom"] = ["view.extents", self.bounds]
        changes["pose"] = ["view.affine", self.pose]
        changes["end"] = ["transaction", 0]
        self.batch(changes, self.ack)

    def ack(self, values):
        self.frames += 1
        if self.frames == 1:
            print("First camera frame acknowledged")


def new_credentials():
    return subprocess.check_output([
        "openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
        "-nodes", "-days", "365", "-subj", "/CN=" + HOST, "-addext", "subjectAltName=IP:" + HOST,
        "-addext", "basicConstraints=critical,CA:FALSE", "-addext", "extendedKeyUsage=serverAuth",
        "-keyout", "/dev/stdout", "-out", "/dev/stdout"], stderr=subprocess.DEVNULL).decode()


def reusable(pem):
    # Leave enough time for a full session before renewing.
    def openssl(*args):
        return subprocess.check_output(["openssl", *args], input=pem.encode(), stderr=subprocess.DEVNULL)

    try:
        openssl("x509", "-checkend", "86400", "-noout")
        if openssl("x509", "-pubkey", "-noout") != openssl("pkey", "-passin", "pass:", "-pubout"):
            return False
        cert = Gio.TlsCertificate.new_from_pem(pem, -1)
        flags = cert.verify(Gio.NetworkAddress.new(HOST, PORT), None)
        return not (flags & ~Gio.TlsCertificateFlags.UNKNOWN_CA)
    except (GLib.Error, subprocess.CalledProcessError):
        return False


def credentials():
    """Keep the private key out of the project, settings exports and logs."""
    try:
        gi.require_version("Secret", "1")
        from gi.repository import Secret
        schema = Secret.Schema.new("org.spacemouse.linux.TLS", Secret.SchemaFlags.NONE,
                                   {"host": Secret.SchemaAttributeType.STRING})
        attrs = {"host": HOST}
        saved = Secret.password_lookup_sync(schema, attrs, None)
        if saved and reusable(saved):
            return saved, "keyring"
        pem = new_credentials()
        if Secret.password_store_sync(schema, attrs, Secret.COLLECTION_DEFAULT,
                                      "3D Space Mouse Monitor - Onshape TLS", pem, None):
            return pem, "keyring"
    except (GLib.Error, ImportError, ValueError):
        pass
    return new_credentials(), "session"


def run():
    mouse = Mouse()
    state = {"axes": None}
    def tick():
        now = time.monotonic()
        sample = mouse.sample(now)
        if sample is not None:
            state["axes"] = sample
        if now - mouse.last > .15:
            state["axes"] = None
        for client in list(clients):
            try:
                client.tick(now, state["axes"])
            except (TypeError, ValueError, np.linalg.LinAlgError):
                client.ws.close(1011, "Invalid camera")
        return True

    def incoming(server, msg, path, query, *_):
        origin = msg.get_request_headers().get_one("Origin")
        if origin and origin != ORIGIN:
            msg.set_status(403, None)
            return
        if origin:
            headers = msg.get_response_headers()
            headers.replace("Access-Control-Allow-Origin", ORIGIN)
            headers.replace("Access-Control-Allow-Private-Network", "true")
            headers.replace("Access-Control-Allow-Methods", "GET, OPTIONS")
        if msg.get_method() == "OPTIONS":
            msg.set_status(204, None)
        elif msg.get_request_headers().get_one("Upgrade"):
            if origin != ORIGIN:
                msg.set_status(403, None)
        elif path in ("/", "/3dconnexion/nlproxy"):
            data = {"port":PORT, "version":"1.4.8.21486"}
            if path == "/":
                data = {"device":mouse.online,"reports":mouse.count,"clients":len(clients),
                        "focus":focused is not None,"frames":sum(s.frames for s in clients)}
            else:
                print("Discovery request")
            msg.set_status(200, None)
            msg.set_response("application/json", Soup.MemoryUse.COPY, json.dumps(data).encode())
        else:
            msg.set_status(404, None)

    def opened(server, msg, path, ws, *_):
        if path == "/buttons":
            key_clients.add(ws)
            ws.connect("closed", lambda *_: key_clients.discard(ws))
            print("Shortcut channel connected")
            return
        clients.add(Session(ws))
        print("WebSocket connected")

    pem, storage = credentials()
    print("Certificate storage:", storage)
    cert = Gio.TlsCertificate.new_from_pem(pem,-1)
    print(subprocess.check_output(["openssl","x509","-fingerprint","-sha256","-noout"],input=pem.encode()).decode().strip())
    server = Soup.Server()
    server.set_tls_certificate(cert)
    server.add_early_handler(None, incoming)
    server.add_websocket_handler(None, ORIGIN, ["wamp"], opened)
    addr = Gio.InetSocketAddress.new_from_string(HOST, PORT)
    server.add_websocket_handler("/buttons", ORIGIN, ["spacemouse.keys"], opened)
    server.listen(addr, Soup.ServerListenOptions.HTTPS)
    print("Listening on", HOST, PORT)
    GLib.timeout_add(10, tick)
    GLib.MainLoop().run()


if __name__ == "__main__":
    run()
