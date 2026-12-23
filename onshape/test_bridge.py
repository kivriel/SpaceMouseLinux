"""Offline checks for the camera and protocol. Never connects to a real browser."""
import json
import time
import unittest

import numpy as np
from gi.repository import GLib

import bridge

POSE = np.eye(4)
POSE[2, 3] = 10
POSE = POSE.flatten(order="F").tolist()
BOUNDS = [-4., -3., -100., 4., 3., 100.]


class FakeSocket:
    def __init__(self):
        self.out = []

    def connect(self, *args):
        pass

    def send_text(self, text):
        self.out.append(json.loads(text))

    def close(self, *args):
        raise AssertionError(args)


class TestBridge(unittest.TestCase):
    def test_axes(self):
        for axis in np.eye(6):
            pose, ext = bridge.camera(POSE, BOUNDS, [0]*3, axis, .025)
            self.assertTrue(pose != POSE or ext != BOUNDS)
            matrix = np.array(pose).reshape(4,4,order="F")
            self.assertAlmostEqual(np.linalg.det(matrix[:3,:3]), 1)
            if any(axis[3:]):
                self.assertAlmostEqual(np.linalg.norm(matrix[:3,3]), 10)
            self.assertEqual(ext[2::3], BOUNDS[2::3])

    def test_dolly(self):
        pose, ext = bridge.camera(POSE, None, [0]*3, [0,1,0,0,0,0], .05)
        self.assertIsNone(ext)
        self.assertTrue(0 < pose[14] < 10)

    def test_fit(self):
        m = np.eye(4)
        m[:2,:2] = [[0,-1],[1,0]]
        m[:3,3] = [7,-3,10]
        values = {"view.affine":m.flatten(order="F"),"model.extents":[-1,-1,-1,3,9,1],
                  "view.extents":BOUNDS, "view.perspective":False}
        pose, ext = bridge.fit_camera(values)
        np.testing.assert_allclose(pose[:12], values["view.affine"][:12])
        np.testing.assert_allclose(pose[12:15], [1,4,10])
        self.assertAlmostEqual(ext[3], 5.4)
        self.assertAlmostEqual(ext[3]/ext[4], 4/3)
        values.update({"view.perspective":True, "view.frustum":[-2,2,-1,1,1,100]})
        pose, ext = bridge.fit_camera(values)
        self.assertIsNone(ext)
        self.assertAlmostEqual(pose[14], 3.7)

    def test_step_buttons(self):
        values = {"view.affine":POSE, "view.extents":BOUNDS, "view.perspective":False}
        _, bounds = bridge.button_camera(values, "zoom_in")
        self.assertAlmostEqual(bounds[3], 3.2)
        values["view.extents"] = bounds
        np.testing.assert_allclose(bridge.button_camera(values, "zoom_out")[1], BOUNDS)
        values.update({"view.perspective":True, "pivot.position":[0,0,0]})
        self.assertEqual(bridge.button_camera(values, "zoom_in")[0][14], 8)
        values["view.affine"] = bridge.button_camera(values, "left90")[0]
        self.assertNotEqual(values["view.affine"], POSE)
        self.assertEqual(bridge.button_camera(values, "right90")[0], POSE)

    def test_views_and_rotations(self):
        values = {"view.affine":POSE,"views.front":POSE,"model.extents":[-2]*3+[2]*3,
                  "view.perspective":False,"view.extents":BOUNDS,"pivot.position":[0,0,0]}
        for key in (*bridge.bm.VIEWS, *bridge.bm.ROTATIONS, "reset"):
            pose, _ = bridge.button_camera(values,key)
            mat = np.array(pose).reshape(4,4,order="F")
            self.assertAlmostEqual(np.linalg.det(mat[:3,:3]),1)
            if key in bridge.bm.ROTATIONS:
                self.assertAlmostEqual(np.linalg.norm(mat[:3,3]),10)
        values["selection.extents"] = [-1]*3+[1]*3
        self.assertLess(bridge.button_camera(values,"selection")[1][3],
                        bridge.button_camera(values,"fit")[1][3])
        values["selection.empty"] = True
        with self.assertRaises(ValueError):
            bridge.button_camera(values,"selection")

    def test_shortcuts(self):
        keys = {1:"ctrl",2:"keys:Shift+F,A"}
        self.assertEqual(bridge.shortcuts(keys,2,3), {"steps":["Shift+F","A"],"mods":["Ctrl"]})
        self.assertIsNone(bridge.shortcuts(keys,0,3))
        self.assertIsNone(bridge.shortcuts({1:"keys:invalid"},1,1))
        self.assertFalse(bridge.bm.custom("keys:A,B,C,D,E"))
        self.assertEqual(bridge.shortcuts({1:"undo"},1,1)["steps"],["Ctrl+Z"])

    def test_session(self):
        socket = FakeSocket()
        s = bridge.Session(socket)
        def receive(msg):
            s.message(socket, None, GLib.Bytes.new(json.dumps(msg).encode()))
        self.assertEqual(socket.out.pop()[0], 0)
        receive([1,"3dconnexion","wss://127.51.68.120/3dconnexion"])
        receive([5,"3dconnexion:3dcontroller/controller0"])
        axes = np.array([1,0,0,0,0,0])
        s.tick(time.monotonic(), axes)
        self.assertFalse(socket.out)
        receive([2,"1","3dx_rpc:update","controller0",{"focus":True}])
        self.assertEqual(socket.out.pop(), [3,"1",{}])
        s.tick(time.monotonic(), axes)
        data = {"view.affine":POSE,"view.perspective":False,"view.extents":BOUNDS,
                "pivot.position":[0,0,0],"view.frustum":None,"model.extents":[-1]*3+[1]*3}
        def drain():
            calls = []
            while socket.out:
                op, topic, call = socket.out.pop(0)
                self.assertEqual(op, 8)
                self.assertEqual(topic, "wss://127.51.68.120/3dconnexion3dcontroller/controller0")
                calls.append(call[4:])
                receive([3,call[1],data[call[4]] if call[2]=="self:read" else True])
            return calls
        self.assertEqual(drain()[-1], ["motion",True])
        s.tick(time.monotonic()+.02, axes)
        frame = drain()
        self.assertEqual(frame[-1], ["transaction",0])
        self.assertLess(frame[1][1][12], 0)
        self.assertEqual(s.frames,1)
        s.pending_action = "fit"
        s.tick(time.monotonic(), axes)
        self.assertEqual(drain(), [["motion", False]])
        s.tick(time.monotonic(), None)
        fit = drain()
        self.assertEqual(sum(c[0]=="view.affine" and len(c)==2 for c in fit),1)
        self.assertEqual(fit[-1], ["motion",False])
        s.tick(time.monotonic(), None)
        self.assertFalse(socket.out)
        s.tick(time.monotonic(), axes)
        drain()
        receive([2,"2","3dx_rpc:update","controller0",{"focus":False}])
        socket.out.pop()
        s.tick(time.monotonic(), axes)
        self.assertEqual(drain(), [["motion",False]])
        s.tick(time.monotonic(), axes)
        self.assertFalse(socket.out)


if __name__ == "__main__":
    unittest.main()
