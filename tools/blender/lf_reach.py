"""Two-bone arm IK for the LAST FAST rig: puts a hand exactly on a grip, phone, thigh or ticket.

Clips stay ordinary keyed Euler rotations; the solver only fills in the arm, forearm and hand
rotations for one sampled frame, on top of whatever the trunk is doing in that frame.
Armature space (Blender): character faces +Y, Z up, their left is −X.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

import lf_human as H

CHAIN = tuple(b for b, _p in H.BONES)
PARENT = dict(H.BONES)


@dataclass
class Reach:
    """Where one hand goes. `at` is the middle of the closed grip."""
    side: str                                    # "l" | "r"
    at: tuple[float, float, float]
    fingers: tuple[float, float, float]          # wrist → knuckles
    palm: tuple[float, float, float]             # the way the palm faces
    elbow: tuple[float, float, float] = (0.0, -0.3, -1.0)   # the way the elbow points
    k: float = 1.0                               # 0 = keep the clip's own arm, 1 = full reach
    follow: str | None = None                    # give `at`/directions in this bone's moving space


def _frame(a: Vector, b: Vector) -> Matrix:
    x = a.normalized()
    y = (b - x * b.dot(x)).normalized()
    return Matrix((x, y, x.cross(y))).transposed()


def _turn(a0: Vector, b0: Vector, a1: Vector, b1: Vector) -> Matrix:
    return _frame(a1, b1) @ _frame(a0, b0).transposed()


def _about(rot: Matrix, src: Vector, dst: Vector) -> Matrix:
    return Matrix.Translation(dst) @ rot.to_4x4() @ Matrix.Translation(-src)


class Rig:
    """Rest geometry of one built character, and forward kinematics without the depsgraph."""

    def __init__(self, arm: bpy.types.Object, pose: H.Pose) -> None:
        self.rest = {b: arm.data.bones[b].matrix_local.copy() for b in CHAIN}
        self.J = {k: Vector(v) for k, v in pose.j.items()}
        self.seated = pose.seated
        self._last: dict[str, Euler] = {}    # keeps neighbouring samples on the same Euler branch

    def fk(self, pose: dict) -> dict[str, Matrix]:
        """Posed armature-space matrix of every bone for an lf_anim pose dictionary."""
        out: dict[str, Matrix] = {}
        for b in CHAIN:
            val = pose.get(b)
            if val is None:
                basis = Matrix.Identity(4)
            elif isinstance(val[0], tuple):
                basis = Matrix.Translation(val[1]) @ Euler(val[0], "XYZ").to_matrix().to_4x4()
            else:
                basis = Euler(val, "XYZ").to_matrix().to_4x4()
            p = PARENT[b]
            out[b] = (out[p] @ self.rest[p].inverted() @ self.rest[b] if p else self.rest[b]) @ basis
        return out

    def begin_clip(self) -> None:
        self._last.clear()

    def solve(self, pose: dict, r: Reach) -> None:
        """Rewrites arm_/forearm_/hand_ of `pose` so the hand of `r.side` meets its target."""
        if r.k <= 0.0:
            return
        s, J = r.side, self.J
        m = self.fk(pose)
        X = {b: m[b] @ self.rest[b].inverted() for b in ("chest", "hips", "head")}
        at, fing, palm, pole = Vector(r.at), Vector(r.fingers), Vector(r.palm), Vector(r.elbow)
        if r.follow is not None:
            F = X[r.follow] if r.follow in X else m[r.follow] @ self.rest[r.follow].inverted()
            at, fing, palm, pole = F @ at, F.to_3x3() @ fing, F.to_3x3() @ palm, F.to_3x3() @ pole
        S0, E0, W0, K0, G0 = J[f"shoulder_{s}"], J[f"elbow_{s}"], J[f"wrist_{s}"], J[f"hand_{s}"], J[f"grip_{s}"]
        f0 = (K0 - W0).normalized()
        n0 = (G0 - K0) - f0 * (G0 - K0).dot(f0)
        Rh = _turn(f0, n0, fing, palm)
        Xh = _about(Rh, G0, at)
        S1, W1 = X["chest"] @ S0, Xh @ W0
        l1, l2 = (E0 - S0).length, (W0 - E0).length
        d = W1 - S1
        dist = min(max(d.length, abs(l1 - l2) + 0.02), l1 + l2 - 0.004)
        if d.length > dist:   # out of reach: the hand stops short instead of the arm stretching
            W1 = S1 + d.normalized() * dist
            Xh = Matrix.Translation(W1 - (Xh @ W0)) @ Xh
        d = (W1 - S1).normalized()
        a = (l1 * l1 - l2 * l2 + dist * dist) / (2.0 * dist)
        h = math.sqrt(max(l1 * l1 - a * a, 1e-6))
        up = (pole - d * pole.dot(d)).normalized()
        E1 = S1 + d * a + up * h
        u0, v0, u1, v1 = (E0 - S0).normalized(), (W0 - E0).normalized(), (E1 - S1).normalized(), (W1 - E1).normalized()
        h0 = u0.cross(v0)
        if h0.length < 0.12 or h0.x < 0.0:
            h0 = Vector((1.0, 0.0, 0.0))
        h1 = u1.cross(v1)
        if h1.length < 1e-3:
            h1 = d.cross(up)
        Ru, Rf = _turn(u0, h0, u1, h1), _turn(v0, h0, v1, h1)
        # The forearm bones roll with the wrist: half of the hand's twist goes into the forearm.
        rel = (Rh @ Rf.transposed()).to_quaternion()
        tw = 2.0 * math.atan2(Vector((rel.x, rel.y, rel.z)).dot(v1), rel.w)
        tw = (tw + math.pi) % math.tau - math.pi
        Rf = Quaternion(v1, tw * 0.55).to_matrix() @ Rf
        want = {f"arm_{s}": _about(Ru, S0, S1), f"forearm_{s}": _about(Rf, E0, E1), f"hand_{s}": _about(Rh, W0, W1)}
        prev = m["chest"] @ self.rest["chest"].inverted()
        for b, Xb in want.items():
            basis = (prev @ self.rest[b]).inverted() @ Xb @ self.rest[b]
            q = basis.to_quaternion()
            if r.k < 1.0:
                cur = pose.get(b, (0.0, 0.0, 0.0))
                cur = cur[0] if isinstance(cur[0], tuple) else cur
                q = Euler(cur, "XYZ").to_quaternion().slerp(q, r.k)
                Xb = prev @ self.rest[b] @ q.to_matrix().to_4x4() @ self.rest[b].inverted()
            e = q.to_euler("XYZ", self._last[b]) if b in self._last else q.to_euler("XYZ")
            self._last[b] = e
            pose[b] = (e.x, e.y, e.z)
            prev = Xb
