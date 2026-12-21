"""LAST FAST character animation library (24 fps, NLA-pushed, specs §10.5).

Every clip is generated from smooth periodic functions of the loop phase t ∈ [0, 1], so loops are
seamless by construction, and every clip keys *every* bone (rotation + location) so that Godot
crossfades never leave a bone stuck in the previous clip's pose.

Pose-space conventions for the lf_human rig (verified against the built armature):
  * Bones pointing up (hips, spine, chest, head): -X leans/nods forward, +X back, Y twists (yaw),
    Z bends sideways.
  * Bones pointing down (standing arm/forearm/leg/shin, seated shin): +X swings the tail forward;
    for forearms +X bends the elbow, for shins -X bends the knee. Left arm/leg +Z = outward,
    right arm/leg -Z = outward.
  * Seated thighs point forward: +X lifts the knee. Seated forearms point forward: +X lifts the hand.
  * Dog bones: body/head point forward (+X pitches up, Z yaws), legs point down (+X forward),
    tail Z wags.

Human clips: idle, walk (standing only), sit, sit_phone, doze (seated only), turn_head, act (per role).
Commuter variety (passenger roles only): seated sit_call, sit_yawn, sit_read, sit_look_window;
standing (passenger_standing) stand_strap, stand_phone.
Dog clips: idle, walk, act.
"""
from __future__ import annotations

import math
from typing import Callable

import bpy
from mathutils import Euler, Vector

FPS = 24
Pose = dict[str, tuple[float, float, float] | tuple[tuple[float, float, float], tuple[float, float, float]]]


# --- waveform helpers (all periodic on t ∈ [0, 1]) ----------------------------------------

def wave(t: float, cycles: float = 1.0, phase: float = 0.0) -> float:
    return math.sin(math.tau * (t * cycles + phase))


def cwave(t: float, cycles: float = 1.0, phase: float = 0.0) -> float:
    return math.cos(math.tau * (t * cycles + phase))


def bump(t: float, center: float, width: float) -> float:
    """Gaussian pulse that wraps around the loop, so it is seamless at t = 0/1."""
    d = (t - center + 0.5) % 1.0 - 0.5
    return math.exp(-(d / max(width, 1e-4)) ** 2)


def hold(t: float, rise: float = 0.2, fall: float = 0.8, soft: float = 0.12) -> float:
    """0 → 1 plateau → 0 envelope, exactly 0 at both ends (for gestures inside a loop)."""
    def sstep(e0: float, e1: float, x: float) -> float:
        k = min(1.0, max(0.0, (x - e0) / max(e1 - e0, 1e-4)))
        return k * k * (3.0 - 2.0 * k)
    return sstep(rise - soft, rise, t) * (1.0 - sstep(fall, fall + soft, t))


# --- action plumbing ----------------------------------------------------------------------

def _apply(arm: bpy.types.Object, pose: Pose) -> None:
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        val = pose.get(pb.name)
        if val is None:
            pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
            pb.location = Vector((0.0, 0.0, 0.0))
        elif isinstance(val[0], tuple):
            pb.rotation_euler = Euler(val[0], "XYZ")
            pb.location = Vector(val[1])
        else:
            pb.rotation_euler = Euler(val, "XYZ")
            pb.location = Vector((0.0, 0.0, 0.0))


def make_clip(arm: bpy.types.Object, name: str, frames: int, pose_fn: Callable[[float], Pose], step: int = 2) -> None:
    """Samples pose_fn(t) every `step` frames (and on the last frame) into a new NLA-pushed action."""
    arm.animation_data_create()
    action = bpy.data.actions.new(name=name)
    arm.animation_data.action = action
    samples = sorted(set(list(range(0, frames, step)) + [frames]))
    for f in samples:
        _apply(arm, pose_fn(f / frames))
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_euler", frame=f + 1)
            pb.keyframe_insert(data_path="location", frame=f + 1)
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 1, action)
    strip.name = name
    arm.animation_data.action = None
    _apply(arm, {})


def _add(p: Pose, bone: str, rot: tuple[float, float, float], loc: tuple[float, float, float] | None = None) -> None:
    """Adds rotation (and location) on top of whatever is already in the pose for that bone."""
    cur = p.get(bone)
    if cur is None:
        cr, cl = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    elif isinstance(cur[0], tuple):
        cr, cl = cur[0], cur[1]
    else:
        cr, cl = cur, (0.0, 0.0, 0.0)
    nr = (cr[0] + rot[0], cr[1] + rot[1], cr[2] + rot[2])
    nl = cl if loc is None else (cl[0] + loc[0], cl[1] + loc[1], cl[2] + loc[2])
    p[bone] = (nr, nl) if any(abs(v) > 1e-9 for v in nl) else nr


# --- role arm overlays (what the hands are holding) -----------------------------------------

def _role_hands(p: Pose, role: str, t: float) -> None:
    if role == "hawker":  # both hands on the tray at the belly
        for side in ("l", "r"):
            _add(p, f"arm_{side}", (0.30, 0.0, -0.04 if side == "l" else 0.04))
            _add(p, f"forearm_{side}", (0.95 + 0.03 * wave(t, 2.0), 0.0, 0.0))
    elif role == "trackwalker":  # lantern hangs from the right hand, slightly forward
        _add(p, "arm_r", (0.12, 0.0, -0.08))
        _add(p, "forearm_r", (0.30, 0.0, 0.0))
    elif role == "chaiwala":  # kettle in the right hand
        _add(p, "arm_r", (0.10, 0.0, -0.05))
        _add(p, "forearm_r", (0.35, 0.0, 0.0))
    elif role == "tc":  # ticket punch held in front of the right hip
        _add(p, "forearm_r", (0.55, 0.0, 0.0))


# --- standing clips -----------------------------------------------------------------------

def _idle(role: str) -> Callable[[float], Pose]:
    def fn(t: float) -> Pose:
        p: Pose = {}
        b = wave(t, 2.0)            # two slow breaths per 8 s loop
        shift = wave(t, 1.0)        # one weight shift left→right→left
        _add(p, "hips", (0.0, 0.0, 0.028 * shift), (0.012 * shift, -0.004 * abs(shift), 0.0))
        _add(p, "spine", (0.010 * b, 0.0, -0.032 * shift))
        _add(p, "chest", (-0.018 * b, 0.0, -0.010 * shift))
        _add(p, "leg_l", (0.0, 0.0, -0.028 * shift))
        _add(p, "leg_r", (0.0, 0.0, -0.028 * shift))
        _add(p, "shin_l", (-0.04 - 0.05 * max(0.0, -shift), 0.0, 0.0))  # the unloaded knee softens
        _add(p, "shin_r", (-0.04 - 0.05 * max(0.0, shift), 0.0, 0.0))
        glance = 0.42 * bump(t, 0.55, 0.07) - 0.30 * bump(t, 0.82, 0.05)
        _add(p, "head", (-0.04 + 0.015 * b, glance, 0.03 * shift))
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            _add(p, f"arm_{side}", (0.03 * b, 0.0, sgn * (0.05 + 0.012 * b)))
            _add(p, f"forearm_{side}", (0.12, 0.0, 0.0))
        _role_hands(p, role, t)
        return p
    return fn


def _walk(role: str) -> Callable[[float], Pose]:
    def leg(phase: float) -> tuple[float, float]:
        thigh = 0.36 * math.cos(math.tau * phase) + 0.03
        knee = -(0.07 + 0.22 * bump(phase, 0.10, 0.07) + 0.80 * bump(phase, 0.70, 0.11))
        return thigh, knee

    arm_amp = {"trackwalker": 0.18, "tc": 0.22, "hawker": 0.0}.get(role, 0.32)

    def fn(t: float) -> Pose:
        p: Pose = {}
        tl, kl = leg(t)
        tr, kr = leg(t + 0.5)
        bob = -0.024 * math.cos(math.tau * 2.0 * t)     # lowest at each heel strike
        twist = 0.07 * math.cos(math.tau * t)
        _add(p, "hips", (0.0, twist, 0.035 * wave(t)), (0.0, bob, 0.0))
        _add(p, "spine", (-0.04, -0.55 * twist, -0.02 * wave(t)))
        _add(p, "chest", (0.0, -0.45 * twist, 0.0))
        _add(p, "head", (0.02 * math.cos(math.tau * 2.0 * t), -0.35 * twist, 0.0))
        _add(p, "leg_l", (tl, 0.0, 0.0))
        _add(p, "leg_r", (tr, 0.0, 0.0))
        _add(p, "shin_l", (kl, 0.0, 0.0))
        _add(p, "shin_r", (kr, 0.0, 0.0))
        for side, sgn, ph in (("l", 1.0, 0.0), ("r", -1.0, 0.5)):
            swing = -arm_amp * math.cos(math.tau * (t + ph))  # counter-swing to the same-side leg
            _add(p, f"arm_{side}", (swing, 0.0, sgn * 0.07))
            _add(p, f"forearm_{side}", (0.22 + 0.35 * max(0.0, swing) / max(arm_amp, 0.01) * min(arm_amp, 0.32), 0.0, 0.0))
        if role == "trackwalker":  # lantern arm barely swings; the lantern bobs with the step
            _add(p, "arm_r", (0.05 * math.cos(math.tau * 2.0 * t), 0.0, 0.0))
        _role_hands(p, role, t)
        return p
    return fn


# --- seated clips -------------------------------------------------------------------------

def _seated_base(t: float, p: Pose) -> None:
    """Breathing plus the coach's sway: everyone on a moving local rocks a little."""
    b = wave(t, 2.0)
    sway = 0.022 * wave(t, 6.0) + 0.009 * wave(t, 11.0, 0.3)
    _add(p, "hips", (0.0, 0.0, 0.4 * sway))
    _add(p, "spine", (0.008 * b, 0.0, sway))
    _add(p, "chest", (-0.016 * b, 0.0, 0.3 * sway))
    _add(p, "head", (0.0, 0.0, -0.6 * sway))
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        _add(p, f"arm_{side}", (0.02 * b, 0.0, sgn * 0.03))


def _sit(t: float) -> Pose:
    p: Pose = {}
    _seated_base(t, p)
    look = 0.55 * bump(t, 0.33, 0.07) - 0.35 * bump(t, 0.72, 0.05)   # glances down the coach
    nod = -0.10 * bump(t, 0.9, 0.04)                                    # tired micro-nod
    _add(p, "head", (-0.07 + nod, look, 0.0))
    _add(p, "leg_l", (0.04 * bump(t, 0.6, 0.15), 0.0, 0.03))           # shifts a leg once
    _add(p, "leg_r", (0.0, 0.0, -0.03))
    return p


def _sit_phone(t: float) -> Pose:
    p: Pose = {}
    _seated_base(t, p)
    look_up = 0.32 * bump(t, 0.62, 0.05)
    _add(p, "spine", (-0.10, 0.0, 0.0))
    _add(p, "chest", (-0.05, 0.0, 0.0))
    _add(p, "head", (-0.50 + look_up, 0.08 * bump(t, 0.62, 0.05), 0.0))
    _add(p, "arm_l", (0.22, 0.0, -0.10))
    _add(p, "arm_r", (0.22, 0.0, 0.10))
    _add(p, "forearm_l", (0.62, 0.0, 0.0))
    _add(p, "forearm_r", (0.62 + 0.035 * wave(t, 24.0), 0.0, 0.0))     # thumb-scrolling twitch
    return p


def _doze(t: float) -> Pose:
    p: Pose = {}
    _seated_base(t, p)
    deep = wave(t, 1.5)
    jerk = bump(t, 0.70, 0.018)              # head drops too far, snaps up, sinks again
    sink = 1.0 - 0.8 * bump(t, 0.74, 0.06)
    _add(p, "spine", (-0.16, 0.0, 0.04))
    _add(p, "chest", (-0.06 + 0.02 * deep, 0.0, 0.0))
    _add(p, "head", (-0.62 * sink + 0.04 * deep + 0.45 * jerk, 0.10, 0.30 * sink))
    for side in ("l", "r"):
        _add(p, f"arm_{side}", (0.06, 0.0, 0.0))
        _add(p, f"forearm_{side}", (-0.08, 0.0, 0.0))
    _add(p, "leg_l", (-0.04, 0.0, 0.06))
    _add(p, "leg_r", (-0.04, 0.0, -0.06))
    return p


def _sit_call(t: float) -> Pose:
    """Phone pressed to the right ear, talking ("haan, bas pahunch raha hoon"): nods, a free-hand gesture."""
    p: Pose = {}
    _seated_base(t, p)
    talk = 0.035 * wave(t, 9.0) + 0.02 * wave(t, 14.0, 0.2)
    listen = bump(t, 0.45, 0.08) + bump(t, 0.85, 0.05)        # pauses: listens, head still, eyes down
    gesture = bump(t, 0.25, 0.06) + 0.7 * bump(t, 0.68, 0.05)
    _add(p, "arm_r", (0.55, 0.0, -0.32))
    _add(p, "forearm_r", (1.85, 0.0, 0.0))
    _add(p, "head", (-0.10 + talk * (1.0 - listen) - 0.12 * listen, 0.05 * wave(t, 2.0), -0.16))
    _add(p, "spine", (-0.05, 0.0, -0.03))
    _add(p, "arm_l", (0.18 + 0.30 * gesture, 0.0, -0.06))
    _add(p, "forearm_l", (0.35 + 0.55 * gesture, 0.0, 0.0))
    return p


def _sit_yawn(t: float) -> Pose:
    """A long yawn with both arms stretching up, then sagging back into the seat (one per loop)."""
    p: Pose = {}
    _seated_base(t, p)                       # periodic base, so the loop seam is invisible
    _add(p, "head", (-0.07, 0.0, 0.0))
    e = hold(t, 0.18, 0.55, 0.14)
    sag = bump(t, 0.72, 0.07)
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        _add(p, f"arm_{side}", (2.35 * e, 0.0, sgn * 0.28 * e))
        _add(p, f"forearm_{side}", (0.55 * e, 0.0, 0.0))
    _add(p, "spine", (0.16 * e - 0.08 * sag, 0.0, 0.0))
    _add(p, "chest", (0.10 * e, 0.0, 0.0))
    _add(p, "head", (0.38 * e - 0.10 * sag, 0.0, 0.06 * e))
    return p


def _sit_read(t: float) -> Pose:
    """Holding a folded newspaper up, eyes scanning lines, one page turn per loop."""
    p: Pose = {}
    _seated_base(t, p)
    turn = bump(t, 0.55, 0.05)
    scan = 0.06 * ((t * 8.0) % 1.0 - 0.5) * (1.0 - turn)      # reading left→right, line by line
    _add(p, "spine", (-0.08, 0.0, 0.0))
    _add(p, "head", (-0.36 + 0.02 * wave(t, 8.0), scan, 0.0))
    _add(p, "arm_l", (0.38, 0.0, -0.04))
    _add(p, "arm_r", (0.38 + 0.25 * turn, 0.0, 0.04 + 0.30 * turn))
    _add(p, "forearm_l", (0.95, 0.0, 0.0))
    _add(p, "forearm_r", (0.95 + 0.30 * turn, 0.0, 0.0))
    return p


def _sit_look_window(t: float) -> Pose:
    """Watching lights stream past: the gaze follows one slowly, then snaps back to the next."""
    p: Pose = {}
    _seated_base(t, p)
    k = (t * 6.0) % 1.0
    follow = k / 0.85 if k < 0.85 else 1.0 - (k - 0.85) / 0.15   # slow drift, quick return
    _add(p, "spine", (0.0, 0.18, 0.0))
    _add(p, "chest", (0.0, 0.12, 0.0))
    _add(p, "head", (0.04, 0.55 + 0.30 * (follow - 0.5), 0.0))
    _add(p, "arm_r", (0.10, 0.0, 0.05))
    return p


# --- standing commuter clips --------------------------------------------------------------

def _stand_strap(t: float) -> Pose:
    """Holding the overhead rail: the body hangs from one arm and sways and braces with the coach."""
    p: Pose = {}
    b = wave(t, 2.0)
    sway = 0.045 * wave(t, 6.0) + 0.018 * wave(t, 11.0, 0.3)
    brace = bump(t, 0.35, 0.03) + 0.7 * bump(t, 0.78, 0.025)  # rail joints: knees soak the jolt
    _add(p, "hips", (0.0, 0.0, 0.6 * sway), (0.02 * sway / 0.045, -0.012 * brace, 0.0))
    _add(p, "spine", (0.01 * b, 0.0, -0.7 * sway))
    _add(p, "chest", (-0.015 * b, 0.0, -0.3 * sway))
    _add(p, "head", (-0.10 - 0.05 * bump(t, 0.6, 0.12), 0.35 * bump(t, 0.2, 0.06), 0.4 * sway))
    _add(p, "arm_r", (2.78, 0.0, -0.14 + 0.5 * sway))
    _add(p, "forearm_r", (0.22, 0.0, 0.0))
    _add(p, "arm_l", (0.05, 0.0, 0.06))
    _add(p, "forearm_l", (0.25, 0.0, 0.0))
    for side in ("l", "r"):
        _add(p, f"leg_{side}", (0.0, 0.0, (-0.05 if side == "l" else 0.05) - 0.5 * sway))
        _add(p, f"shin_{side}", (-0.06 - 0.12 * brace, 0.0, 0.0))
    return p


def _stand_phone(t: float) -> Pose:
    p = _idle("passenger_standing")(t)
    _add(p, "head", (-0.42 + 0.30 * bump(t, 0.7, 0.05), 0.0, 0.0))
    for side, sgn in (("l", 1.0), ("r", -1.0)):
        _add(p, f"arm_{side}", (0.30, 0.0, -sgn * 0.12))
        _add(p, f"forearm_{side}", (1.30 + (0.03 * wave(t, 24.0) if side == "r" else 0.0), 0.0, 0.0))
    return p


# --- shared / role clips ------------------------------------------------------------------

def _turn_head(seated: bool) -> Callable[[float], Pose]:
    """Non-looping eerie turn toward the viewer; Godot holds the last frame."""
    def fn(t: float) -> Pose:
        p: Pose = {}
        k = t * t * (3.0 - 2.0 * t)
        _add(p, "spine", (0.0, 0.22 * k, 0.0))
        _add(p, "head", (-0.06 * k, 0.88 * k, 0.12 * k))
        if not seated:
            for side, sgn in (("l", 1.0), ("r", -1.0)):
                _add(p, f"arm_{side}", (0.0, 0.0, sgn * 0.05))
        return p
    return fn


def _act(role: str, seated: bool) -> tuple[int, Callable[[float], Pose]]:
    if role == "tc":  # checks a ticket: holds it up, punches it, lowers
        def fn(t: float) -> Pose:
            p = _idle(role)(t * 0.25)
            e = hold(t, 0.22, 0.78, 0.16)
            _add(p, "arm_r", (0.45 * e, 0.0, 0.12 * e))
            _add(p, "forearm_r", (0.85 * e + 0.12 * bump(t, 0.5, 0.03), 0.0, 0.0))
            _add(p, "arm_l", (0.40 * e, 0.0, -0.14 * e))
            _add(p, "forearm_l", (1.05 * e, 0.0, 0.0))
            _add(p, "head", (-0.28 * e, 0.0, 0.0))
            _add(p, "chest", (-0.06 * e, 0.0, 0.0))
            return p
        return 48, fn
    if role == "hawker":  # leans in with the tray, calling to both sides of the aisle
        def fn(t: float) -> Pose:
            p = _idle(role)(t * 0.33)
            e = hold(t, 0.15, 0.85, 0.12)
            _add(p, "spine", (-0.14 * e, 0.0, 0.0))
            _add(p, "head", (0.08 * e, 0.55 * wave(t) * e, 0.0))
            return p
        return 72, fn
    if role == "darwaza":  # hangs on the door pole, leaning out into the wind
        def fn(t: float) -> Pose:
            p = _idle(role)(t * 0.33)
            e = hold(t, 0.18, 0.82, 0.14)
            gust = 0.04 * wave(t, 3.0)
            _add(p, "arm_r", (2.45 * e, 0.0, -0.25 * e))
            _add(p, "forearm_r", (0.35 * e, 0.0, 0.0))
            _add(p, "spine", (0.0, 0.0, (0.20 + gust) * e))
            _add(p, "chest", (0.0, 0.0, 0.08 * e))
            _add(p, "head", (0.05 * e, 0.65 * e, -0.10 * e))
            _add(p, "leg_l", (0.0, 0.0, 0.10 * e))
            return p
        return 72, fn
    if role == "trackwalker":  # raises the lantern and swings it as a signal
        def fn(t: float) -> Pose:
            p = _idle(role)(t * 0.25)
            e = hold(t, 0.2, 0.8, 0.15)
            _add(p, "arm_r", (1.05 * e, 0.0, 0.30 * wave(t, 2.0) * e))
            _add(p, "forearm_r", (0.25 * e, 0.0, 0.0))
            _add(p, "head", (-0.12 * e, -0.15 * e, 0.0))
            return p
        return 48, fn
    if role == "chaiwala":  # pours a long stream of cutting chai into a glass
        def fn(t: float) -> Pose:
            p = _idle(role)(t * 0.33)
            e = hold(t, 0.15, 0.85, 0.12)
            pour = bump(t, 0.5, 0.14)
            _add(p, "arm_r", (0.95 * e + 0.25 * pour, 0.25 * pour, 0.0))
            _add(p, "forearm_r", (0.65 * e, 0.0, 0.0))
            _add(p, "arm_l", (0.45 * e, 0.0, -0.12 * e))
            _add(p, "forearm_l", (1.00 * e, 0.0, 0.0))
            _add(p, "head", (-0.30 * e, -0.10 * e, 0.0))
            return p
        return 72, fn
    if seated:  # startled awake: jerks upright, looks around, settles
        def fn(t: float) -> Pose:
            p = _sit(t * 0.2)
            jolt = bump(t, 0.12, 0.05)
            _add(p, "spine", (0.14 * jolt, 0.0, 0.0))
            _add(p, "head", (0.22 * jolt, 0.55 * bump(t, 0.42, 0.09) - 0.50 * bump(t, 0.7, 0.09), 0.0))
            for side in ("l", "r"):
                _add(p, f"forearm_{side}", (0.25 * jolt, 0.0, 0.0))
            return p
        return 48, fn

    def fn(t: float) -> Pose:  # generic standing: looks over the shoulder
        p = _idle(role)(t * 0.25)
        e = hold(t, 0.2, 0.8, 0.15)
        _add(p, "spine", (0.0, 0.30 * e, 0.0))
        _add(p, "head", (0.0, 0.70 * e, 0.0))
        return p
    return 48, fn


def add_human_actions(arm: bpy.types.Object, role: str, seated: bool) -> list[str]:
    clips: list[str] = []
    if seated:
        make_clip(arm, "sit", 192, _sit); clips.append("sit")
        make_clip(arm, "sit_phone", 192, _sit_phone); clips.append("sit_phone")
        make_clip(arm, "doze", 192, _doze); clips.append("doze")
        make_clip(arm, "idle", 192, _sit); clips.append("idle")  # seated idle == sit (scripts may ask for either)
    else:
        make_clip(arm, "idle", 192, _idle(role)); clips.append("idle")
        make_clip(arm, "walk", 24, _walk(role), step=1); clips.append("walk")
    if role.startswith("passenger"):
        if seated:
            for name, fn in (("sit_call", _sit_call), ("sit_read", _sit_read), ("sit_look_window", _sit_look_window)):
                make_clip(arm, name, 192, fn); clips.append(name)
            make_clip(arm, "sit_yawn", 120, _sit_yawn); clips.append("sit_yawn")
        else:
            make_clip(arm, "stand_strap", 192, _stand_strap); clips.append("stand_strap")
            make_clip(arm, "stand_phone", 192, _stand_phone); clips.append("stand_phone")
    make_clip(arm, "turn_head", 48, _turn_head(seated)); clips.append("turn_head")
    frames, fn = _act(role, seated)
    make_clip(arm, "act", frames, fn); clips.append("act")
    return clips


# --- dog ----------------------------------------------------------------------------------

def _dog_idle(t: float) -> Pose:
    p: Pose = {}
    pant = wave(t, 12.0)
    _add(p, "body", (0.012 * pant, 0.0, 0.0))
    look = 0.45 * bump(t, 0.35, 0.08) - 0.35 * bump(t, 0.7, 0.06)
    _add(p, "head", (0.05 * wave(t, 2.0) + 0.02 * pant, 0.0, look))
    _add(p, "tail", (0.15, 0.0, 0.22 * wave(t, 3.0)))
    return p


def _dog_walk(t: float) -> Pose:
    p: Pose = {}
    for bone, ph in (("leg_fl", 0.0), ("leg_br", 0.0), ("leg_fr", 0.5), ("leg_bl", 0.5)):
        _add(p, bone, (0.38 * math.cos(math.tau * (t + ph)), 0.0, 0.0))
    _add(p, "body", (0.0, 0.035 * wave(t), 0.0), (0.0, 0.0, 0.012 * math.cos(math.tau * 2.0 * t)))
    _add(p, "head", (-0.05 * math.cos(math.tau * 2.0 * t), 0.0, 0.0))
    _add(p, "tail", (0.20, 0.0, 0.18 * wave(t)))
    return p


def _dog_act(t: float) -> Pose:
    p: Pose = {}
    wag = wave(t, 6.0)
    _add(p, "tail", (0.35, 0.0, 0.65 * wag))
    _add(p, "body", (0.0, 0.05 * wag, 0.0))
    _add(p, "head", (0.16 + 0.05 * bump(t, 0.5, 0.05), 0.0, 0.0))
    _add(p, "head", (0.0, 0.28 * wave(t), 0.0))  # curious head tilt
    _add(p, "leg_fl", (0.25 * bump(t, 0.5, 0.06), 0.0, 0.0))  # little paw lift
    return p


def add_dog_actions(arm: bpy.types.Object) -> list[str]:
    make_clip(arm, "idle", 96, _dog_idle)
    make_clip(arm, "walk", 24, _dog_walk, step=1)
    make_clip(arm, "act", 48, _dog_act)
    return ["idle", "walk", "act"]
