"""Clips for the people of LAST FAST (24 fps). Trunk and head move on smooth periodic curves; hands
are placed by IK (lf_reach) on what they really touch: a thigh, a bag, a phone, the strap.
Every clip keys every bone, so Godot's crossfades never leave one stuck (see lf_anim).

Seated:   sit, idle (= sit), doze, sit_look_window, sit_yawn, sit_talk, sit_watch, turn_head, act,
          + sit_phone, sit_call (phone) or sit_read (newspaper)
Standing: stand_strap, stand_strap_look, idle, turn_head (+ stand_strap_phone)
Walkers:  idle, walk, act, turn_head
"""
from __future__ import annotations

import math
from typing import Callable

import bpy
from mathutils import Vector

from lf_anim import Pose, _add, bump, hold, make_clip, wave
from lf_reach import Reach, Rig

GRIP_BAR_M = 1.695                      # centre of a hanging grip's bar above the coach floor
STRAP_AT = (0.17, 0.27, GRIP_BAR_M)     # where a standing commuter holds it (→ commuters.json "hand")
LONG, WALK = 192, 26


class Actor:
    """One character's clip factory: knows its proportions and what it holds."""

    def __init__(self, arm: bpy.types.Object, pose, role: str, hold_item: str) -> None:
        self.arm, self.rig, self.role, self.item = arm, Rig(arm, pose), role, hold_item
        self.J = self.rig.J
        self.clips: list[str] = []

    def clip(self, name: str, frames: int, fn: Callable[[float], tuple[Pose, list[Reach]]], step: int = 2) -> None:
        self.rig.begin_clip()

        def sample(t: float) -> Pose:
            p, reach = fn(t)
            for r in reach:
                self.rig.solve(p, r)
            return p
        make_clip(self.arm, name, frames, sample, step)
        self.clips.append(name)

    # --- where hands rest -------------------------------------------------------------------
    def lap(self, s: str, k: float = 1.0, lift: float = 0.0) -> Reach:
        """Palm down on the thigh, or on top of whatever sits in the lap."""
        sx = -1.0 if s == "l" else 1.0
        if self.item in ("backpack", "handbag", "tiffin"):
            top = {"backpack": 0.33, "handbag": 0.20, "tiffin": 0.19}[self.item]
            y = {"backpack": 0.115, "handbag": 0.105, "tiffin": 0.12}[self.item]
            at = (sx * (0.075 if self.item != "tiffin" else 0.055), self.J["belly"].y + y + 0.02, self.J["lap_l"].z + top + lift)
            return Reach(s, at, (-sx * 0.75, 0.62, -0.18), (0.0, 0.15, -1.0), (sx * 0.75, -0.35, -0.6), k)
        p = self.J[f"lap_{s}"]
        return Reach(s, (p.x - sx * 0.012, p.y, p.z + 0.008 + lift), (-sx * 0.28, 1.0, -0.10), (0.05 * sx, 0.0, -1.0), (sx * 0.55, -0.7, -0.4), k)

    def phone(self, s: str = "r", up: float = 0.0, dx: float = 0.0) -> Reach:
        """Held low in front of the chest, screen to the face."""
        c, sx = self.J["chest"], -1.0 if s == "l" else 1.0
        return Reach(s, (sx * (0.055 + dx), self.J["belly"].y + 0.20, c.z + 0.02 + up),
                     (-sx * 0.80, 0.22, 0.42), (0.0, -0.80, 0.60), (sx * 0.55, -0.15, -0.8))

    def ear(self) -> Reach:
        e = self.J["eye_r"]
        return Reach("r", (e.x + 0.075, e.y - 0.055, e.z - 0.035), (-0.10, -0.42, 0.88), (-1.0, 0.12, -0.04), (0.65, 0.45, -0.75), follow="head")

    def side(self, s: str) -> Reach:
        """Hanging loose beside the leg."""
        g, sx = self.J[f"grip_{s}"], -1.0 if s == "l" else 1.0
        return Reach(s, (g.x, g.y, g.z), (0.0, 0.06, -1.0), (-sx, 0.15, 0.0), (sx * 0.4, -1.0, 0.0))

    # --- seated -----------------------------------------------------------------------------
    def base(self, t: float) -> Pose:
        """Breathing, and the coach rocking everyone the same way."""
        p: Pose = {}
        b = wave(t, 2.0)
        sway = 0.020 * wave(t, 6.0) + 0.008 * wave(t, 11.0, 0.3)
        _add(p, "hips", (0.0, 0.0, 0.35 * sway))
        _add(p, "spine", (0.008 * b, 0.0, sway))
        _add(p, "chest", (-0.016 * b, 0.0, 0.3 * sway))
        _add(p, "head", (0.0, 0.0, -0.6 * sway))
        return p

    def sit(self, t: float):
        p = self.base(t)
        look = 0.55 * bump(t, 0.33, 0.07) - 0.35 * bump(t, 0.72, 0.05)
        _add(p, "spine", (-0.03, 0.10 * look, 0.0))
        _add(p, "head", (-0.09 - 0.10 * bump(t, 0.9, 0.04), 0.9 * look, 0.05 * look))
        _add(p, "leg_l", (0.03 * bump(t, 0.6, 0.12), 0.0, 0.0))
        tap = 0.006 * max(0.0, wave(t, 18.0)) * bump(t, 0.5, 0.10)
        return p, [self.lap("l"), self.lap("r", lift=tap)]

    def sit_phone(self, t: float):
        p = self.base(t)
        up = bump(t, 0.62, 0.05)
        laugh = 0.03 * wave(t, 30.0) * bump(t, 0.25, 0.035)
        _add(p, "spine", (-0.10 + laugh, 0.0, 0.0))
        _add(p, "chest", (-0.05, 0.0, 0.0))
        _add(p, "head", (-0.40 + 0.36 * up, -0.06 + 0.40 * up, 0.04))
        r = self.phone(up=0.004 * wave(t, 6.0) - 0.05 * up)
        return p, [r, self.lap("l")]

    def sit_call(self, t: float):
        p = self.base(t)
        listen = min(1.0, bump(t, 0.45, 0.08) + bump(t, 0.85, 0.05))
        talk = (0.035 * wave(t, 9.0) + 0.02 * wave(t, 14.0, 0.2)) * (1.0 - listen)
        g = bump(t, 0.25, 0.06) + 0.7 * bump(t, 0.68, 0.05)
        _add(p, "spine", (-0.05, 0.05 * wave(t), -0.03))
        _add(p, "head", (-0.10 + talk - 0.12 * listen, 0.10 * wave(t, 2.0), 0.10))
        free = self.lap("l", lift=0.0)
        a = Vector(free.at).lerp(Vector((-0.20, self.J["belly"].y + 0.30, self.J["chest"].z - 0.02)), g)
        d = Vector(free.palm).lerp(Vector((0.35, -0.2, 1.0)), g)
        free = Reach("l", tuple(a), free.fingers if g < 0.05 else tuple(Vector(free.fingers).lerp(Vector((0.25, 1.0, 0.2)), g)), tuple(d), free.elbow)
        return p, [self.ear(), free]

    def doze(self, t: float):
        p = self.base(t)
        deep = wave(t, 1.0)
        jerk = bump(t, 0.70, 0.016)              # drops too far, snaps up, sinks again
        sink = 1.0 - 0.75 * bump(t, 0.745, 0.06)
        _add(p, "spine", (-0.13, 0.03, 0.03))
        _add(p, "chest", (-0.08 + 0.02 * deep, 0.0, 0.02))
        _add(p, "head", (-0.56 * sink + 0.03 * deep + 0.36 * jerk, 0.10, 0.22 * sink))
        return p, [self.lap("l"), self.lap("r")]

    def sit_look_window(self, t: float):
        p = self.base(t)
        k = (t * 6.0) % 1.0
        follow = k / 0.85 if k < 0.85 else 1.0 - (k - 0.85) / 0.15   # a lamp drifts past, then the next
        _add(p, "spine", (0.0, 0.16, 0.0))
        _add(p, "chest", (0.0, 0.10, 0.0))
        _add(p, "head", (0.02, 0.50 + 0.26 * (follow - 0.5), 0.0))
        return p, [self.lap("l"), self.lap("r")]

    def sit_yawn(self, t: float):
        """A real yawn: head back, hand to the mouth, then the sag."""
        p = self.base(t)
        e = hold(t, 0.24, 0.62, 0.16)
        sag = bump(t, 0.82, 0.07)
        _add(p, "spine", (0.10 * e - 0.07 * sag, 0.0, 0.0))
        _add(p, "chest", (0.09 * e, 0.0, 0.0))
        _add(p, "head", (-0.07 + 0.26 * e - 0.12 * sag, 0.0, 0.05 * e))
        rest = self.lap("r")
        eye = self.J["eye_r"]
        mouth = Vector((0.030, eye.y + 0.075, eye.z - 0.075)) + Vector((0, -0.045, 0.02)) * e
        at = Vector(rest.at).lerp(mouth, e) + Vector((0.05, 0.10, 0.0)) * math.sin(math.pi * e)
        r = Reach("r", tuple(at), tuple(Vector(rest.fingers).lerp(Vector((-0.75, 0.05, 0.65)), e)),
                  tuple(Vector(rest.palm).lerp(Vector((-0.15, -1.0, 0.1)), e)), (0.75, -0.1, -0.8))
        return p, [self.lap("l"), r]

    def sit_talk(self, t: float):
        """Half a conversation with the person opposite: nods, a turned palm, a shrug."""
        p = self.base(t)
        speak = hold(t, 0.12, 0.50, 0.06)
        nod = 0.05 * wave(t, 12.0) * (1.0 - speak) * bump(t, 0.75, 0.10)
        g = speak * (0.65 + 0.35 * wave(t, 5.0))
        _add(p, "spine", (-0.05, 0.06, 0.0))
        _add(p, "head", (-0.03 + 0.03 * wave(t, 10.0) * speak + nod, 0.18 + 0.10 * wave(t, 3.0) * speak, 0.05 * wave(t, 2.0)))
        rest = self.lap("r")
        at = Vector(rest.at).lerp(Vector((0.17, self.J["belly"].y + 0.27, self.J["chest"].z - 0.06)), g)
        r = Reach("r", tuple(at), tuple(Vector(rest.fingers).lerp(Vector((-0.2, 1.0, 0.25)), g)),
                  tuple(Vector(rest.palm).lerp(Vector((-0.45, -0.1, 0.9)), g)), rest.elbow)
        return p, [self.lap("l"), r]

    def sit_watch(self, t: float):
        """Checks the time, looks up the coach, checks again."""
        p = self.base(t)
        e = min(1.0, hold(t, 0.16, 0.34, 0.08) + hold(t, 0.62, 0.76, 0.08))
        away = bump(t, 0.50, 0.06)
        _add(p, "spine", (-0.05 * e, 0.0, 0.0))
        _add(p, "head", (-0.07 - 0.30 * e, 0.12 * e + 0.6 * away, 0.0))
        rest = self.lap("l")
        at = Vector(rest.at).lerp(Vector((0.03, self.J["belly"].y + 0.21, self.J["chest"].z - 0.03)), e)
        r = Reach("l", tuple(at), tuple(Vector(rest.fingers).lerp(Vector((1.0, 0.15, 0.12)), e)),
                  tuple(Vector(rest.palm).lerp(Vector((0.0, 0.62, -0.78)), e)), (-0.8, -0.1, -0.6))
        return p, [r, self.lap("r")]

    def sit_read(self, t: float):
        """The paper held open by both edges; one page straightened per loop."""
        p = self.base(t)
        turn = bump(t, 0.55, 0.04)
        scan = 0.07 * ((t * 8.0) % 1.0 - 0.5) * (1.0 - turn)
        _add(p, "spine", (-0.06, 0.0, 0.0))
        _add(p, "head", (-0.28 + 0.02 * wave(t, 8.0), scan, 0.0))
        y, z = self.J["belly"].y + 0.24, self.J["chest"].z + 0.05 + 0.006 * wave(t, 6.0)
        r = Reach("r", (0.17, y, z), (-0.92, 0.30, 0.10), (-0.15, -0.86, 0.50), (0.6, -0.2, -0.8))
        l_ = Reach("l", (-0.15 - 0.02 * turn, y + 0.02 * turn, z), (0.92, 0.30, 0.10), (0.15, -0.86, 0.50), (-0.6, -0.2, -0.8))
        return p, [r, l_]

    def startled(self, t: float):
        p = self.base(t * 0.25)
        j = bump(t, 0.12, 0.05)
        _add(p, "spine", (0.14 * j, 0.0, 0.0))
        _add(p, "head", (0.22 * j - 0.06, 0.55 * bump(t, 0.42, 0.09) - 0.50 * bump(t, 0.7, 0.09), 0.0))
        return p, [self.lap("l", lift=0.03 * j), self.lap("r", lift=0.03 * j)]

    # --- standing ---------------------------------------------------------------------------
    def strap(self, t: float, phone: bool = False, look: float = 0.0):
        """The fist stays on the bar; everything below it rides the coach."""
        p: Pose = {}
        b = wave(t, 2.0)
        sway = 0.038 * wave(t, 6.0) + 0.014 * wave(t, 11.0, 0.3)
        brace = bump(t, 0.35, 0.03) + 0.7 * bump(t, 0.78, 0.025)    # rail joints: the knees take it
        # hips shift over planted feet
        _add(p, "hips", (0.0, 0.03, 0.55 * sway), (0.34 * sway, 0.0, 0.0))
        _add(p, "spine", (-0.03 + 0.01 * b, -0.04, -0.7 * sway - 0.03))
        _add(p, "chest", (-0.015 * b, -0.05, -0.2 * sway))
        _add(p, "head", ((-0.44 if phone else -0.10) - 0.05 * bump(t, 0.6, 0.12),
                         0.30 * bump(t, 0.2, 0.06) + look * (0.55 + 0.25 * wave(t, 1.0)), 0.4 * sway))
        for s, sx in (("l", 1.0), ("r", -1.0)):
            _add(p, f"leg_{s}", (0.05 * brace, 0.0, sx * 0.055 - 0.95 * sway))
            _add(p, f"shin_{s}", (-0.03 - 0.10 * brace, 0.0, 0.0))
        reach = [Reach("r", STRAP_AT, (0.0, 0.30, 0.95), (0.0, 0.95, -0.30), (0.75, 0.25, -0.65))]
        if phone:
            r = self.phone("l", up=-0.02 + 0.004 * wave(t, 6.0))
            reach.append(r)
        else:
            _add(p, "arm_l", (0.04 + 0.03 * wave(t, 6.0, 0.1), 0.0, 0.07))
            _add(p, "forearm_l", (0.20, 0.0, 0.0))
        return p, reach

    def idle(self, t: float):
        p: Pose = {}
        b, shift = wave(t, 2.0), wave(t, 1.0)
        _add(p, "hips", (0.0, 0.0, 0.028 * shift), (0.012 * shift, -0.004 * abs(shift), 0.0))
        _add(p, "spine", (0.010 * b, 0.0, -0.032 * shift))
        _add(p, "chest", (-0.018 * b, 0.0, -0.010 * shift))
        for s in ("l", "r"):
            _add(p, f"leg_{s}", (0.0, 0.0, -0.028 * shift))
        _add(p, "shin_l", (-0.04 - 0.05 * max(0.0, -shift), 0.0, 0.0))
        _add(p, "shin_r", (-0.04 - 0.05 * max(0.0, shift), 0.0, 0.0))
        _add(p, "head", (-0.04 + 0.015 * b, 0.42 * bump(t, 0.55, 0.07) - 0.30 * bump(t, 0.82, 0.05), 0.03 * shift))
        for s, sx in (("l", 1.0), ("r", -1.0)):
            _add(p, f"arm_{s}", (0.03 * b, 0.0, sx * (0.06 + 0.012 * b)))
            _add(p, f"forearm_{s}", (0.16, 0.0, 0.0))
        return p, self.carry(t, 0.0)

    def carry(self, t: float, step: float) -> list[Reach]:
        """What a walker's hands are busy with while standing or walking."""
        J, w = self.J, 0.012 * step * math.cos(math.tau * 2.0 * t)
        if self.role == "tc":        # pad against the belly, right hand by the pocket
            return [Reach("l", (-0.06, J["belly"].y + 0.13, J["belly"].z + 0.05 + w), (0.80, 0.50, 0.15), (0.05, -0.35, 1.0), (-0.7, -0.5, -0.6))]
        if self.role == "trackwalker":
            return [Reach("r", (0.27, 0.17, 1.00 + w), (0.0, 0.75, -0.62), (-1.0, 0.0, 0.0), (0.5, -0.9, -0.3))]
        if self.role == "chaiwala":
            return [Reach("r", (0.29, 0.12, 0.93 + w), (0.0, 0.40, -0.92), (-1.0, 0.0, 0.0), (0.5, -0.9, -0.3))]
        return []

    def walk(self, t: float):
        def leg(ph: float) -> tuple[float, float]:
            thigh = 0.36 * math.cos(math.tau * ph) + 0.03
            return thigh, -(0.07 + 0.22 * bump(ph, 0.10, 0.07) + 0.80 * bump(ph, 0.70, 0.11))
        p: Pose = {}
        c = math.cos(math.tau * t)
        bob, twist = -0.022 * math.cos(math.tau * 2.0 * t), 0.07 * c
        (tl, kl), (tr, kr) = leg(t), leg(t + 0.5)
        _add(p, "hips", (0.0, twist, 0.035 * wave(t)), (0.0, bob, 0.0))
        _add(p, "spine", (-0.04, -0.55 * twist, -0.02 * wave(t)))
        _add(p, "chest", (0.0, -0.45 * twist, 0.0))
        _add(p, "head", (0.02 * math.cos(math.tau * 2.0 * t), -0.35 * twist, 0.0))
        _add(p, "leg_l", (tl, 0.0, 0.0)); _add(p, "leg_r", (tr, 0.0, 0.0))
        _add(p, "shin_l", (kl, 0.0, 0.0)); _add(p, "shin_r", (kr, 0.0, 0.0))
        amp = {"constable": 0.20, "tc_faceless": 0.05}.get(self.role, 0.30)
        for s, sx, ph in (("l", 1.0, 0.0), ("r", -1.0, 0.5)):
            sw = -amp * math.cos(math.tau * (t + ph))
            if self.role == "constable" and s == "r":
                sw *= 0.5
            _add(p, f"arm_{s}", (sw, 0.0, sx * 0.08))
            _add(p, f"forearm_{s}", (0.20 + 0.9 * max(0.0, sw), 0.0, 0.0))
            _add(p, f"hand_{s}", (0.08 * wave(t + ph), 0.0, 0.0))
        return p, self.carry(t, 1.0)

    def act(self, t: float):
        """What each walker does when he reaches you."""
        p, _r = self.idle(t * 0.25)
        J, e = self.J, hold(t, 0.20, 0.80, 0.14)
        r = self.role
        if r in ("tc", "tc_faceless"):      # palm up, waiting for the ticket
            _add(p, "spine", (-0.06 * e, 0.0, 0.0))
            _add(p, "head", (-0.12 * e, 0.0, (0.10 if r == "tc" else 0.30) * e))
            at = Vector(J["grip_r"]).lerp(Vector((0.13, 0.42, 1.10)), e)
            out = [Reach("r", tuple(at), tuple(Vector((0.0, 0.1, -1.0)).lerp(Vector((-0.12, 1.0, 0.05)), e)),
                         tuple(Vector((-1.0, 0.1, 0.0)).lerp(Vector((-0.12, 0.0, 1.0)), e)), (0.5, -0.8, -0.4))]
            return p, out + self.carry(0.0, 0.0)
        if r == "constable":                # flat hand up: wait. Then waves you past.
            wv = 0.10 * wave(t, 3.0) * bump(t, 0.60, 0.13)
            _add(p, "head", (-0.05 * e, 0.12 * wave(t, 2.0) * e, 0.0))
            at = Vector(J["grip_l"]).lerp(Vector((-0.20 + wv, 0.38, 1.32)), e)
            return p, [Reach("l", tuple(at), tuple(Vector((0.0, 0.1, -1.0)).lerp(Vector((0.05 + 2.0 * wv, 0.15, 1.0)), e)),
                             tuple(Vector((1.0, 0.1, 0.0)).lerp(Vector((0.1, 1.0, -0.1)), e)), (-0.6, -0.6, -0.6))]
        if r == "darwaza":                  # hangs out of the doorway by one hand on the pole
            gust = 0.05 * wave(t, 3.0)
            _add(p, "spine", (0.0, 0.0, (0.16 + gust) * e))
            _add(p, "head", (0.05 * e, 0.65 * e, -0.10 * e))
            at = Vector(J["grip_r"]).lerp(Vector((0.36, 0.16, 1.52)), e)
            return p, [Reach("r", tuple(at), tuple(Vector((0.0, 0.1, -1.0)).lerp(Vector((0.55, 0.82, 0.1)), e)),
                             tuple(Vector((-1.0, 0.1, 0.0)).lerp(Vector((-0.8, 0.55, 0.0)), e)), (0.7, -0.4, -0.6))]
        if r == "trackwalker":              # lifts the lamp and swings it
            at = Vector((0.27, 0.17, 1.00)).lerp(Vector((0.24 + 0.10 * wave(t, 2.0), 0.40, 1.42)), e)
            _add(p, "head", (0.05 * e, -0.15 * e, 0.0))
            return p, [Reach("r", tuple(at), (0.0, 0.75, -0.62), (-1.0, 0.0, 0.0), (0.6, -0.6, -0.6))]
        if r == "chaiwala":                 # the long pour into a glass
            pour = bump(t, 0.5, 0.14)
            at = Vector((0.29, 0.12, 0.93)).lerp(Vector((0.16, 0.34, 1.22 + 0.16 * pour)), e)
            _add(p, "head", (-0.22 * e, -0.10 * e, 0.0))
            low = Vector(J["grip_l"]).lerp(Vector((-0.06, 0.44, 0.98)), e)
            return p, [Reach("r", tuple(at), (-0.2, 0.55 - 0.5 * pour, -0.80), (-1.0, 0.2 * pour, 0.0), (0.6, -0.7, -0.4)),
                       Reach("l", tuple(low), tuple(Vector((0.0, 0.1, -1.0)).lerp(Vector((0.7, 0.7, 0.0)), e)),
                             tuple(Vector((1.0, 0.1, 0.0)).lerp(Vector((0.6, -0.5, 0.4)), e)), (-0.6, -0.7, -0.4))]
        _add(p, "spine", (0.0, 0.30 * e, 0.0))
        _add(p, "head", (0.0, 0.70 * e, 0.0))
        return p, []

    def turn_head(self, t: float):
        """Plays once, holds the last frame: they look at you."""
        k = t * t * (3.0 - 2.0 * t)
        p: Pose = {}
        _add(p, "spine", (0.0, 0.22 * k, 0.0))
        _add(p, "head", (-0.06 * k, 0.88 * k, 0.12 * k))
        if self.rig.seated:
            return p, [self.lap("l"), self.lap("r")]
        return p, self.carry(0.0, 0.0)

    # --- clip lists -------------------------------------------------------------------------
    def build(self) -> list[str]:
        if self.rig.seated:
            self.clip("sit", LONG, self.sit)
            self.clip("idle", LONG, self.sit)
            self.clip("doze", LONG, self.doze)
            self.clip("sit_look_window", LONG, self.sit_look_window)
            self.clip("sit_yawn", 132, self.sit_yawn)
            self.clip("sit_talk", LONG, self.sit_talk)
            self.clip("sit_watch", 144, self.sit_watch)
            if self.item == "phone":
                self.clip("sit_phone", LONG, self.sit_phone)
                self.clip("sit_call", LONG, self.sit_call)
            if self.item == "newspaper":
                self.clip("sit_read", LONG, self.sit_read)
            self.clip("act", 48, self.startled)
        elif self.role == "commuter":
            self.clip("stand_strap", LONG, self.strap)
            self.clip("stand_strap_look", LONG, lambda t: self.strap(t, look=1.0))
            if self.item == "phone":
                self.clip("stand_strap_phone", LONG, lambda t: self.strap(t, phone=True))
            self.clip("idle", LONG, self.idle)
        else:
            self.clip("idle", LONG, self.idle)
            self.clip("walk", WALK, self.walk, 1)
            self.clip("act", 96, self.act)
        self.clip("turn_head", 48, self.turn_head)
        return self.clips
