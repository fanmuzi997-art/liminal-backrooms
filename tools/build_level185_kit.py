"""
Blender 5.3 Level 185 ("The Next Train to Depart From Platform _____") authoring kit.

Run:
    F:/SteamLibrary/steamapps/common/Blender/blender.exe --background --factory-startup --python-exit-code 1 --python tools/build_level185_kit.py

Outputs:
    - source_assets/blender/level185_modular_kit.blend (editable source, separate from Level 0)
    - assets/models/l185_*.glb (ONLY new Level 185 meshes; Level 0 GLBs are never touched)
    - tools/level185_kit_manifest.json (shared dimensions/collider data for Godot prefab assembly)

Reference: Level 185 on Backrooms Wiki (CC BY-SA 3.0)  - King's Cross Victorian twin barrel train sheds,
yellow stock brick, brick arcade dividing every 4 platforms (occasionally bricked or fitted with doors),
skylight primary lighting, split-flap boards, parked British Rail blue & grey stock with yellow ends.
"""

import json
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

from level185_mesh_utils import Builder, vadd, vsub, vscale, vdot, vcross, vnorm, vlen, vlerp, to_b, from_b
from export_blender_to_glb import export_kit_to_glb

BLEND_OUT = os.path.join(PROJECT_ROOT, "source_assets", "blender", "level185_modular_kit.blend")
GLB_OUT_DIR = os.path.join(PROJECT_ROOT, "assets", "models")
MANIFEST_OUT = os.path.join(SCRIPT_DIR, "level185_kit_manifest.json")

# ---- Shared station constants (Godot world coordinates unless local stated) ----
R_SPAN = 14.4
Y_SPRING = 6.0
VAULT_CENTERS_X = [-15.0, 15.0]
Z_TRACK_SOUTH = 12.0
Z_NORTH = -114.0
Z_SCREEN_SOUTH = 18.0
Z_ARCADE_END = 6.0
PLATFORM_LEN = Z_TRACK_SOUTH - Z_NORTH  # 126.0 m

TRACK_CENTERS_X = [-23.1, -15.0, -6.9, 6.9, 15.0, 23.1]
PLATFORMS = [
    {"x": -27.15, "label": "4", "key": "p4"},
    {"x": -19.05, "label": "3", "key": "p3"},
    {"x": -10.95, "label": "2", "key": "p2"},
    {"x": -2.85, "label": "1", "key": "p1"},
    {"x": 2.85, "label": "-1", "key": "n1"},
    {"x": 10.95, "label": "-2", "key": "n2"},
    {"x": 19.05, "label": "-3", "key": "n3"},
    {"x": 27.15, "label": "-4", "key": "n4"},
]

ARCADE_MODULES = [
    {"z": 0.0, "kind": "open"},
    {"z": -12.0, "kind": "open"},
    {"z": -24.0, "kind": "bricked"},
    {"z": -36.0, "kind": "open"},
    {"z": -48.0, "kind": "open"},
    {"z": -60.0, "kind": "door"},
    {"z": -72.0, "kind": "open"},
    {"z": -84.0, "kind": "bricked"},
    {"z": -96.0, "kind": "open"},
    {"z": -108.0, "kind": "open"},
]  # 10 modules x 12m covering z in [-114, +6]

# Coach geometry constants (local Y above rail top)
COACH_L = 22.8
COACH_HALF_W = 1.37
COACH_INNER_HALF_W = 1.27
COACH_FLOOR_Y = 1.14
COACH_CEIL_Y = 3.38
COACH_DOOR_Z = [-10.4, 10.4]
COACH_DOOR_W = 1.10
COACH_DOOR_HEAD_Y = 3.10
COACH_BOGIE_Z = [-8.6, 8.6]
COACH_PITCH = COACH_L + 0.50  # 23.30 m between coupled coach centres

HST_L = 17.8
HST_BOGIE_Z = [-5.9, 5.9]
DELTIC_L = 20.8
DELTIC_BOGIE_Z = [-6.9, 6.9]


# ---- Material slot registry (exact names matched by build_level185_materials.gd) ----
SLOT_COLORS = [
    ("mat_l185_brick_wall", (0.62, 0.48, 0.32, 1), 0.0, 0.85),
    ("mat_l185_brick_voussoir", (0.68, 0.53, 0.37, 1), 0.0, 0.82),
    ("mat_l185_platform_side", (0.40, 0.32, 0.23, 1), 0.0, 0.90),
    ("mat_l185_york_stone", (0.55, 0.51, 0.45, 1), 0.0, 0.85),
    ("mat_l185_stone_string", (0.60, 0.57, 0.50, 1), 0.0, 0.80),
    ("mat_l185_coping_stone", (0.72, 0.69, 0.63, 1), 0.0, 0.78),
    ("mat_l185_safety_line", (0.80, 0.61, 0.21, 1), 0.0, 0.80),
    ("mat_l185_roof_iron", (0.22, 0.21, 0.22, 1), 0.48, 0.62),
    ("mat_l185_glazing_bar", (0.28, 0.27, 0.28, 1), 0.32, 0.65),
    ("mat_l185_roof_slate", (0.22, 0.22, 0.25, 1), 0.05, 0.85),
    ("mat_l185_skylight_glass", (0.80, 0.82, 0.78, 0.4), 0.0, 0.2),
    ("mat_l185_window_glass", (0.20, 0.26, 0.30, 0.4), 0.0, 0.1),
    ("mat_l185_valley_lead", (0.42, 0.43, 0.45, 1), 0.6, 0.6),
    ("mat_l185_steel_polished", (0.70, 0.70, 0.72, 1), 0.9, 0.26),
    ("mat_l185_rail_rust", (0.30, 0.20, 0.14, 1), 0.3, 0.8),
    ("mat_l185_wood_dark", (0.24, 0.18, 0.13, 1), 0.0, 0.9),
    ("mat_l185_wood_warm", (0.58, 0.40, 0.24, 1), 0.0, 0.75),
    ("mat_l185_ballast", (0.30, 0.28, 0.26, 1), 0.0, 0.9),
    ("mat_l185_board_casing", (0.12, 0.12, 0.13, 1), 0.35, 0.5),
    ("mat_l185_board_back", (0.04, 0.04, 0.045, 1), 0.0, 0.9),
    ("mat_l185_splitflap_pos", (0.06, 0.06, 0.06, 1), 0.0, 0.6),
    ("mat_l185_splitflap_neg", (0.06, 0.06, 0.06, 1), 0.0, 0.6),
    ("mat_l185_sign_default", (0.85, 0.83, 0.75, 1), 0.0, 0.4),
    ("mat_l185_clock_face", (0.90, 0.88, 0.80, 1), 0.0, 0.5),
    ("mat_l185_clock_case", (0.10, 0.10, 0.11, 1), 0.5, 0.45),
    ("mat_l185_clock_hand", (0.03, 0.03, 0.035, 1), 0.3, 0.3),
    ("mat_l185_door_wood", (0.14, 0.20, 0.16, 1), 0.0, 0.65),
    ("mat_l185_brass", (0.62, 0.49, 0.24, 1), 0.82, 0.34),
    ("mat_l185_br_blue", (0.17, 0.30, 0.48, 1), 0.18, 0.5),
    ("mat_l185_ic_grey", (0.68, 0.66, 0.60, 1), 0.15, 0.5),
    ("mat_l185_coach_white", (0.78, 0.77, 0.72, 1), 0.0, 0.5),
    ("mat_l185_train_yellow", (0.88, 0.65, 0.16, 1), 0.12, 0.5),
    ("mat_l185_train_roof", (0.28, 0.27, 0.28, 1), 0.25, 0.7),
    ("mat_l185_buffer_red", (0.54, 0.14, 0.11, 1), 0.0, 0.6),
    ("mat_l185_underframe", (0.12, 0.11, 0.11, 1), 0.6, 0.6),
    ("mat_l185_wheel_steel", (0.56, 0.56, 0.58, 1), 0.9, 0.3),
    ("mat_l185_rubber", (0.075, 0.07, 0.075, 1), 0.0, 0.88),
    ("mat_l185_lamp_lens", (1.0, 0.96, 0.85, 1), 0.0, 0.2),
    ("mat_l185_tail_lamp", (0.6, 0.05, 0.04, 1), 0.0, 0.3),
    ("mat_l185_coach_wall", (0.77, 0.73, 0.63, 1), 0.0, 0.68),
    ("mat_l185_coach_wood", (0.58, 0.40, 0.24, 1), 0.0, 0.55),
    ("mat_l185_moquette", (0.18, 0.28, 0.45, 1), 0.0, 0.92),
    ("mat_l185_lino", (0.22, 0.26, 0.34, 1), 0.0, 0.65),
    ("mat_l185_aluminum", (0.70, 0.71, 0.72, 1), 0.85, 0.38),
    ("mat_l185_carriage_lamp", (0.96, 0.94, 0.86, 1), 0.0, 0.4),
    ("mat_l185_leather", (0.34, 0.21, 0.12, 1), 0.0, 0.6),
    ("mat_plenum_black", (0.02, 0.02, 0.02, 1), 0.0, 0.98),
]


def create_preview_materials():
    mats = {}
    for name, col, metal, rough in SLOT_COLORS:
        m = bpy.data.materials.new(name=name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = col
            bsdf.inputs["Metallic"].default_value = metal
            bsdf.inputs["Roughness"].default_value = rough
            if name in ("mat_l185_skylight_glass", "mat_l185_window_glass"):
                bsdf.inputs["Alpha"].default_value = col[3]
        mats[name] = m
    return mats


# ---- Geometry helpers specific to architecture ----

def arch_point_xz(a, b, y_s, theta, u_off=0.0):
    # Ellipse in (u, y) where u is Z offset for walls along X, theta in [0..pi] from +u to -u
    return (a * math.cos(theta) + u_off, y_s + b * math.sin(theta))


def arch_voussoirs(mb: Builder, a: float, b: float, y_s: float, x_face: float, thickness_x: float,
                   direction_sign: float, z_center: float = 0.0, ring_w_a: float = 0.34,
                   ring_w_b: float = 0.30, count: int = 25, mat: str = "mat_l185_brick_voussoir"):
    """Individual wedge voussoir bricks around an elliptical arch, proud on wall face."""
    x_outer = x_face + direction_sign * thickness_x
    gap = 0.0045  # angular gap -> ~1cm mortar joint
    for j in range(count):
        t0 = math.pi * (j / count) + gap * 0.5
        t1 = math.pi * ((j + 1) / count) - gap * 0.5
        a_o = a + ring_w_a
        b_o = b + ring_w_b
        # inner & outer points at theta0, theta1
        z_i0 = z_center + a * math.cos(t0)
        y_i0 = y_s + b * math.sin(t0)
        z_i1 = z_center + a * math.cos(t1)
        y_i1 = y_s + b * math.sin(t1)
        z_o0 = z_center + a_o * math.cos(t0)
        y_o0 = y_s + b_o * math.sin(t0)
        z_o1 = z_center + a_o * math.cos(t1)
        y_o1 = y_s + b_o * math.sin(t1)

        xa, xb = sorted((x_face, x_outer))
        # 8 corners
        p000 = (xa, y_i0, z_i0)
        p001 = (xb, y_i0, z_i0)
        p010 = (xa, y_o0, z_o0)
        p011 = (xb, y_o0, z_o0)
        p100 = (xa, y_i1, z_i1)
        p101 = (xb, y_i1, z_i1)
        p110 = (xa, y_o1, z_o1)
        p111 = (xb, y_o1, z_o1)

        def q(c4, hint, uvs=None):
            if uvs is None:
                uvs = [(0, 1), (1, 1), (1, 0), (0, 0)]
            mb.poly(c4, uvs, mat, smooth=False, hint=hint)

        q([p001, p101, p111, p011], (direction_sign, 0, 0), [(0, 0), (0.5, 0), (0.5, 0.35), (0, 0.35)])
        q([p000, p010, p110, p100], (-direction_sign, 0, 0), [(0, 0), (0.5, 0), (0.5, 0.35), (0, 0.35)])
        q([p000, p100, p101, p001], (0, -1, 0))  # intrados bottom
        q([p010, p011, p111, p110], (0, 1, 0))  # extrados top
        if j == 0:
            q([p000, p001, p011, p010], (0, 0, -1))
        if j == count - 1:
            q([p100, p110, p111, p101], (0, 0, 1))


def arch_spandrel_x(mb: Builder, x_face: float, z_center: float, a: float, b: float, y_s: float,
                    y_top: float, mat: str, normal_x: float, segments: int = 28):
    """Fills area between ellipse top curve and flat y_top on plane x=x_face (no overlaps)."""
    for i in range(segments):
        t0 = math.pi * (i / segments)
        t1 = math.pi * ((i + 1) / segments)
        z0 = z_center + a * math.cos(t0)
        y0 = y_s + b * math.sin(t0)
        z1 = z_center + a * math.cos(t1)
        y1 = y_s + b * math.sin(t1)
        q = [(x_face, y0, z0), (x_face, y1, z1), (x_face, y_top, z1), (x_face, y_top, z0)]
        uv = [(0, 0.2), (0.1, 0.2), (0.1, 0.0), (0, 0.0)]
        mb.poly(q, uv, mat, smooth=False, hint=(normal_x, 0, 0))


def arch_soffit_along_x(mb: Builder, x0: float, x1: float, z_center: float, a: float, b: float,
                        y_s: float, mat: str, segments: int = 32):
    """Curved underside (intrados) of an arch extruded between x0..x1."""
    for i in range(segments):
        t0 = math.pi * (i / segments)
        t1 = math.pi * ((i + 1) / segments)
        z0 = z_center + a * math.cos(t0)
        y0 = y_s + b * math.sin(t0)
        z1 = z_center + a * math.cos(t1)
        y1 = y_s + b * math.sin(t1)
        q = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1)]
        uv = [(0, 0), (x1 - x0, 0), (x1 - x0, 0.3), (0, 0.3)]
        mb.poly(q, uv, mat, smooth=True, hint=(0.0, y_s - y0, z_center - z0))


# ============================================================================
# 1. ROOF STRUCTURE (iron truss ribs, skylight glass, slate bands, glazing bars)
# ============================================================================

def build_arch_rib(name: str, primary: bool, mats, col, zoo):
    mb = Builder(name, mats)
    n = 44
    r_in, r_out = R_SPAN, R_SPAN + 0.52
    ys = 0.0
    pin, pout = [], []
    for i in range(n + 1):
        th = math.pi - (math.pi * i / n)
        pin.append((r_in * math.cos(th), ys + r_in * math.sin(th), 0.0))
        pout.append((r_out * math.cos(th), ys + r_out * math.sin(th), 0.0))

    mb.tube_path(pin, 0.075 if primary else 0.062, 8, "mat_l185_roof_iron")
    mb.tube_path(pout, 0.070 if primary else 0.058, 8, "mat_l185_roof_iron")

    for i in range(n + 1):
        # radial post
        mb.tube_path([pin[i], pout[i]], 0.026 if primary else 0.02, 5, "mat_l185_roof_iron", cap_ends=False)
        if i < n:
            # diagonal web strut zig-zag
            a, b = (pin[i], pout[i + 1]) if i % 2 == 0 else (pout[i], pin[i + 1])
            mb.tube_path([a, b], 0.022 if primary else 0.018, 5, "mat_l185_roof_iron", cap_ends=False)

    if primary:
        # Spoked decorative cast-iron spandrel roundels along the lower haunches
        for th in [0.77 * math.pi, 0.82 * math.pi, 0.87 * math.pi, 0.92 * math.pi,
                   0.08 * math.pi, 0.13 * math.pi, 0.18 * math.pi, 0.23 * math.pi]:
            rr = r_in - 0.38
            cx, cy = rr * math.cos(th), ys + rr * math.sin(th)
            ring_pts = []
            r_ring = 0.33
            for k in range(20):
                a = 2.0 * math.pi * k / 20.0
                ring_pts.append((cx + r_ring * math.cos(a), cy + r_ring * math.sin(a), 0.0))
            mb.tube_path(ring_pts, 0.022, 6, "mat_l185_roof_iron", closed_loop=True, cap_ends=False)
            for s_ang in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
                pa = (cx + 0.02 * math.cos(s_ang), cy + 0.02 * math.sin(s_ang), 0.0)
                pb = (cx + r_ring * math.cos(s_ang), cy + r_ring * math.sin(s_ang), 0.0)
                mb.tube_path([pa, pb], 0.013, 4, "mat_l185_roof_iron", cap_ends=False)
            # Link roundel to inner chord
            chord_p = (r_in * math.cos(th), ys + r_in * math.sin(th), 0.0)
            mb.tube_path([(cx, cy, 0.0), chord_p], 0.022, 5, "mat_l185_roof_iron", cap_ends=False)

    # Cast iron springing shoes
    for sx in (-1.0, 1.0):
        mb.box((sx * r_in, ys + 0.12, 0.0), (0.46, 0.42, 0.34), "mat_l185_roof_iron", bevel=0.02)

    return mb.finish(col, mats, zoo)


def build_roof_glass_skin(mats, col, zoo):
    # Local pivot (0,0,0) = vault centre X, springing height Y (placed at (xc, Y_SPRING, 0) in scene)
    mb = Builder("l185_roof_glass_skin", mats)
    r_g = R_SPAN + 0.06
    th0, th1 = 0.1875 * math.pi, 0.8125 * math.pi  # upper 5/8 centred on crown
    na = 40
    zs = [Z_NORTH + (Z_SCREEN_SOUTH - Z_NORTH) * (j / 44.0) for j in range(45)]  # -114 .. +18 exact 3m bays
    for ia in range(na):
        a0 = th0 + (th1 - th0) * (ia / na)
        a1 = th0 + (th1 - th0) * ((ia + 1) / na)
        arc_len = (a1 - a0) * r_g
        u0 = ia * (arc_len)
        u1 = u0 + arc_len
        for jz in range(len(zs) - 1):
            z0, z1 = zs[jz], zs[jz + 1]
            p00 = (r_g * math.cos(a0), r_g * math.sin(a0), z0)
            p10 = (r_g * math.cos(a1), r_g * math.sin(a1), z0)
            p11 = (r_g * math.cos(a1), r_g * math.sin(a1), z1)
            p01 = (r_g * math.cos(a0), r_g * math.sin(a0), z1)
            uv = [(u0, -z0), (u1, -z0), (u1, -z1), (u0, -z1)]
            mb.poly([p00, p10, p11, p01], uv, "mat_l185_skylight_glass", smooth=True, hint=(-math.cos(a0), -math.sin(a0), 0))
    return mb.finish(col, mats, zoo)


def build_roof_slate_skin(mats, col, zoo):
    mb = Builder("l185_roof_slate_skin", mats)
    r_i, r_o = R_SPAN + 0.14, R_SPAN + 0.30
    bands = [(0.0, 0.1875 * math.pi), (0.8125 * math.pi, math.pi)]  # lower 3/8 two side skirts
    zs = [Z_NORTH, Z_SCREEN_SOUTH]
    for b_idx, (ta, tb) in enumerate(bands):
        na = 14
        for ia in range(na):
            a0 = ta + (tb - ta) * (ia / na)
            a1 = ta + (tb - ta) * ((ia + 1) / na)
            v0 = (a0 - ta) * R_SPAN
            v1 = (a1 - ta) * R_SPAN
            for jz in range(len(zs) - 1):
                z0, z1 = zs[jz], zs[jz + 1]
                # inner surface (visible from inside)
                qi = [
                    (r_i * math.cos(a0), r_i * math.sin(a0), z0),
                    (r_i * math.cos(a1), r_i * math.sin(a1), z0),
                    (r_i * math.cos(a1), r_i * math.sin(a1), z1),
                    (r_i * math.cos(a0), r_i * math.sin(a0), z1),
                ]
                mb.poly(qi, [(z0, v0), (z0, v1), (z1, v1), (z1, v0)], "mat_l185_roof_slate", smooth=True,
                        hint=(-math.cos(a0), -math.sin(a0), 0))
                # outer weather skin (blocks directional sun shadows cleanly)
                qo = [
                    (r_o * math.cos(a0), r_o * math.sin(a0), z0),
                    (r_o * math.cos(a0), r_o * math.sin(a0), z1),
                    (r_o * math.cos(a1), r_o * math.sin(a1), z1),
                    (r_o * math.cos(a1), r_o * math.sin(a1), z0),
                ]
                mb.poly(qo, [(z0, v0), (z1, v0), (z1, v1), (z0, v1)], "mat_l185_roof_slate", smooth=True,
                        hint=(math.cos(a0), math.sin(a0), 0))
            # radial step caps along top of band and eave
            if ia == 0 or ia == na - 1:
                a = ta if ia == 0 else tb
                hint = (math.sin(a), -math.cos(a), 0) if ia == 0 else (-math.sin(a), math.cos(a), 0)
                for jz in range(len(zs) - 1):
                    z0, z1 = zs[jz], zs[jz + 1]
                    q = [
                        (r_i * math.cos(a), r_i * math.sin(a), z0),
                        (r_o * math.cos(a), r_o * math.sin(a), z0),
                        (r_o * math.cos(a), r_o * math.sin(a), z1),
                        (r_i * math.cos(a), r_i * math.sin(a), z1),
                    ]
                    mb.poly(q, [(0, 0), (0.3, 0), (0.3, 1), (0, 1)], "mat_l185_roof_iron", smooth=False, hint=hint)
    # End rim seals at z ends so roof skins are closed volumes
    for z_end, hz in ((Z_NORTH, -1.0), (Z_SCREEN_SOUTH, 1.0)):
        for (ta, tb) in bands:
            na = 14
            for ia in range(na):
                a0 = ta + (tb - ta) * (ia / na)
                a1 = ta + (tb - ta) * ((ia + 1) / na)
                q = [
                    (r_i * math.cos(a0), r_i * math.sin(a0), z_end),
                    (r_o * math.cos(a0), r_o * math.sin(a0), z_end),
                    (r_o * math.cos(a1), r_o * math.sin(a1), z_end),
                    (r_i * math.cos(a1), r_i * math.sin(a1), z_end),
                ]
                mb.poly(q, [(0, 0), (1, 0), (1, 1), (0, 1)], "mat_l185_roof_iron", smooth=False, hint=(0, 0, hz))
    return mb.finish(col, mats, zoo)


def build_roof_glazing_bars(mats, col, zoo):
    mb = Builder("l185_roof_glazing_bars", mats)
    r_bar = R_SPAN + 0.035
    th0, th1 = 0.1875 * math.pi, 0.8125 * math.pi
    # Longitudinal glazing bars (19 bays of ~1.49m)
    n_long = 20
    for i in range(n_long):
        th = th0 + (th1 - th0) * (i / (n_long - 1))
        x = r_bar * math.cos(th)
        y = r_bar * math.sin(th)
        mb.box((x, y, (Z_NORTH + Z_SCREEN_SOUTH) * 0.5), (0.05, 0.08, Z_SCREEN_SOUTH - Z_NORTH),
               "mat_l185_glazing_bar", bevel=0.006, seg=1)
    # Transverse glazing bars every 1.5m in Z
    z = Z_NORTH
    while z <= Z_SCREEN_SOUTH + 1e-4:
        pts = []
        for k in range(19):
            th = th0 + (th1 - th0) * (k / 18.0)
            pts.append(((r_bar - 0.03) * math.cos(th), (r_bar - 0.03) * math.sin(th), z))
        mb.tube_path(pts, 0.026, 5, "mat_l185_glazing_bar", cap_ends=False)
        z += 1.5
    # Heavy structural purlins across whole vault at R = R_SPAN - 0.06 (under ribs & bars)
    n_purl = 17
    for i in range(n_purl):
        th = 0.04 * math.pi + 0.92 * math.pi * (i / (n_purl - 1))
        rp = R_SPAN - 0.06
        x, y = rp * math.cos(th), rp * math.sin(th)
        mb.box((x, y, (Z_NORTH + Z_SCREEN_SOUTH) * 0.5), (0.09, 0.11, Z_SCREEN_SOUTH - Z_NORTH),
               "mat_l185_roof_iron", bevel=0.01, seg=1)
    return mb.finish(col, mats, zoo)


# ============================================================================
# 2. WALLS: outer brick wall bays, arcade dividing bays (3 variants), screens
# ============================================================================

def build_outer_wall_bay(mats, col, zoo):
    """Length 12m along local Z (-6..+6). Inner face at local x=0 facing +X, body toward -X."""
    mb = Builder("l185_outer_wall_bay", mats)
    wall_mat = "mat_l185_brick_wall"
    # Airtight solid back core x in [-0.8, -0.16], y in [-1.35, 6.0] (no internal end faces at module butt joints)
    mb.box((-0.48, (-1.35 + 6.0) * 0.5, 0.0), (0.64, 7.35, 12.0), wall_mat, skip_dirs=("+Z", "-Z"))

    # Two blind arched niches per 12m module at z_local = -3.0 and +3.0
    niche_z = [-3.0, 3.0]
    hw = 1.5
    y_sill = 1.05
    y_spring = 3.55
    y_top = 6.0

    # Lower apron y in [-1.3, y_sill] (full inner face, subdivided <=0.34m)
    mb.subdiv_quad((0.0, -1.3, -6.0), (0.0, -1.3, 6.0), (0.0, y_sill, 6.0), (0.0, y_sill, -6.0), wall_mat, hint=(1, 0, 0))

    # Solid Z strips around niches (u = z)
    holes = [(zc - hw, zc + hw, y_sill, y_spring) for zc in niche_z]
    # Vertical flat strips between y_sill and y_top excluding arch holes:
    # Use z-slice segments and wall_rect_holes (plane_axis='x') for exact decomposition including door-like rect below arch crown
    # Build flat rectangular portions: y from y_sill to y_spring -> holes only rect up to y_spring
    mb.wall_rect_holes("x", -0.08, 0.16, -6.0, 6.0, y_sill, y_spring,
                       holes, wall_mat, mat_inner=None, face_normal_sign=1.0)
    # Spandrels between semicircular arch curve and y_top on x=0
    for zc in niche_z:
        arch_spandrel_x(mb, 0.0, zc, hw, hw, y_spring, y_top, wall_mat, 1.0, segments=24)
        # Fill rectangular corners from hw circle to y_spring? Spandrel covers arc->y_top fully.
        # Side jamb reveals x from -0.15 to 0 at z = zc +- hw from y_sill to y_spring
        for sgn, hz in ((1.0, 1.0), (-1.0, -1.0)):
            zj = zc + sgn * hw
            q = [( -0.15, y_sill, zj), (0.0, y_sill, zj), (0.0, y_spring, zj), (-0.15, y_spring, zj)]
            mb.poly(q, [(0, 0), (0.15, 0), (0.15, 1), (0, 1)], "mat_l185_platform_side", hint=(0, 0, -sgn))
        # Recessed back panel at x = -0.15 (above backing -0.16 -> zero z-fight, zero leak)
        # Rectangle up to y_spring
        mb.subdiv_quad((-0.15, y_sill, zc - hw), (-0.15, y_sill, zc + hw), (-0.15, y_spring, zc + hw), (-0.15, y_spring, zc - hw),
                       "mat_l185_platform_side", hint=(1, 0, 0))
        # Semicircular fan back panel + curved intrados soffit from x=-0.15 to 0
        seg = 20
        for i in range(seg):
            t0 = math.pi * i / seg
            t1 = math.pi * (i + 1) / seg
            z0, z1 = zc + hw * math.cos(t0), zc + hw * math.cos(t1)
            y0, y1 = y_spring + hw * math.sin(t0), y_spring + hw * math.sin(t1)
            # back fan tri
            mb.poly([(-0.15, y_spring, zc), (-0.15, y0, z0), (-0.15, y1, z1)], [(0.5, 0.5), (0, 1), (1, 1)],
                    "mat_l185_platform_side", smooth=False, hint=(1, 0, 0))
            # intrados soffit
            q = [(-0.15, y0, z0), (0.0, y0, z0), (0.0, y1, z1), (-0.15, y1, z1)]
            mb.poly(q, [(0, 0), (0.15, 0), (0.15, 0.3), (0, 0.3)], "mat_l185_brick_voussoir", smooth=True,
                    hint=(0, y_spring - y0, zc - z0))

        # Projecting brick arch ring voussoirs on inner wall face (proud +X)
        arch_voussoirs(mb, hw, hw, y_spring, 0.0, 0.085, 1.0, z_center=zc, ring_w_a=0.30, ring_w_b=0.30, count=21)
        # Stone sill projecting at y_sill
        mb.box((0.04, y_sill - 0.035, zc), (0.22, 0.08, 2 * hw + 0.34), "mat_l185_stone_string", bevel=0.01)

    # Fill small corner gaps between niche semicircle bounding box (y_spring..y_top strips already covered by spandrel)
    # Note spandrel covers z in [zc-hw, zc+hw] from curve up to y_top -> complete.

    # Fill solid Z strips outside niche spans between y_spring and y_top (prevents sky/white square gaps)
    for za, zb in ((-6.0, -4.5), (-1.5, 1.5), (4.5, 6.0)):
        mb.wall_rect_holes("x", -0.08, 0.16, za, zb, y_spring, y_top, [], wall_mat, mat_inner=None, face_normal_sign=1.0)

    # Central brick pilaster at z_local = 0 aligned with primary ribs (protrudes to x = +0.22)
    mb.subdiv_quad((0.22, -1.3, -0.55), (0.22, -1.3, 0.55), (0.22, 6.0, 0.55), (0.22, 6.0, -0.55), wall_mat, hint=(1, 0, 0))
    for sgn in (-1.0, 1.0):
        zj = sgn * 0.55
        mb.subdiv_quad((0.0, -1.3, zj), (0.22, -1.3, zj), (0.22, 6.0, zj), (0.0, 6.0, zj), wall_mat, hint=(0, 0, -sgn))
    # Pilaster front face covers existing wall face behind it (offset 0.22m -> no z-fighting)

    # Stone impost cap block on pilaster at springing line
    mb.box((0.20, 5.96, 0.0), (0.50, 0.24, 1.34), "mat_l185_stone_string", bevel=0.015)
    # Wall top cornice band along entire module
    mb.box((-0.30, 6.04, 0.0), (0.95, 0.10, 12.0), "mat_l185_stone_string", skip_dirs=("-Z", "+Z"))

    # Cast-iron stanchion column on pilaster front (x = +0.34) with base & capital shoe
    mb.cyl_between((0.34, 0.0, 0.0), (0.34, 5.86, 0.0), 0.13, 12, "mat_l185_roof_iron")
    mb.box((0.34, 0.20, 0.0), (0.40, 0.40, 0.40), "mat_l185_roof_iron", bevel=0.02)
    mb.box((0.26, 5.80, 0.0), (0.52, 0.18, 0.52), "mat_l185_roof_iron", bevel=0.015)

    return mb.finish(col, mats, zoo)


def build_arcade_bay(kind: str, mats, col, zoo):
    name = f"l185_arcade_bay_{kind}"
    mb = Builder(name, mats)
    wall_mat = "mat_l185_brick_wall"
    a = 2.5          # opening half-width along Z
    b = 1.6          # ellipse rise above springing
    y_s = 3.0        # springing height
    y_top = 6.0      # wall top (springing line of vault)
    x_in = -0.6
    x_out = 0.6

    # Piers along Z: [-6, -2.5] and [+2.5, +6] -> emit only clean boundary faces (no internal butt-end faces, no overlaps)
    for za, zb in ((-6.0, -a), (a, 6.0)):
        mb.subdiv_quad((x_in, y_top, za), (x_out, y_top, za), (x_out, y_top, zb), (x_in, y_top, zb), wall_mat, hint=(0, 1, 0))
        mb.subdiv_quad((x_out, -0.5, za), (x_out, -0.5, zb), (x_out, y_top, zb), (x_out, y_top, za), wall_mat, hint=(1, 0, 0))
        mb.subdiv_quad((x_in, -0.5, zb), (x_in, -0.5, za), (x_in, y_top, za), (x_in, y_top, zb), wall_mat, hint=(-1, 0, 0))

    # Opening vertical jambs from y=-0.5 to y_s at z = +-a (facing into opening)
    mb.subdiv_quad((x_in, -0.5, -a), (x_out, -0.5, -a), (x_out, y_s, -a), (x_in, y_s, -a), wall_mat, hint=(0, 0, 1))
    mb.subdiv_quad((x_out, -0.5, a), (x_in, -0.5, a), (x_in, y_s, a), (x_out, y_s, a), wall_mat, hint=(0, 0, -1))

    # Elliptical spandrels & soffit & voussoir rings on both faces
    arch_spandrel_x(mb, x_out, 0.0, a, b, y_s, y_top, wall_mat, 1.0, segments=32)
    arch_spandrel_x(mb, x_in, 0.0, a, b, y_s, y_top, wall_mat, -1.0, segments=32)
    arch_soffit_along_x(mb, x_in, x_out, 0.0, a, b, y_s, "mat_l185_brick_voussoir", segments=36)
    arch_voussoirs(mb, a, b, y_s, x_out, 0.12, 1.0, z_center=0.0, count=25)
    arch_voussoirs(mb, a, b, y_s, x_in, 0.12, -1.0, z_center=0.0, count=25)

    # Stone impost springer bands at y = y_s on both faces and jambs
    for sgn_x in (1.0, -1.0):
        xf = sgn_x * 0.64
        for zc_imp in (-a - 0.22, a + 0.22):
            mb.box((xf, y_s, zc_imp), (0.12, 0.16, 0.56), "mat_l185_stone_string", bevel=0.01)

    if kind == "bricked":
        # Recessed brick infill faces at x = +-0.46 following ellipse curve (inset 14cm from wall faces),
        # Z span inset 4mm inside jamb planes so NO coplanar overlap with jamb reveals.
        xa, xb = -0.46, 0.46
        zi_a = -a + 0.004
        zi_b = a - 0.004
        segs = 32
        for i in range(segs):
            z0 = zi_a + (zi_b - zi_a) * (i / segs)
            z1 = zi_a + (zi_b - zi_a) * ((i + 1) / segs)
            def top_y(zz):
                t = max(0.0, 1.0 - (zz / a) ** 2)
                return y_s + b * math.sqrt(t)
            y0, y1 = top_y(z0), top_y(z1)
            for x_f, n_x in ((xb, 1.0), (xa, -1.0)):
                hmax = max(y0, y1)
                rows = max(1, int(math.ceil(hmax / 0.34)))
                for k in range(rows):
                    ya0 = y0 * k / rows
                    yb0 = y1 * k / rows
                    ya1 = y0 * (k + 1) / rows
                    yb1 = y1 * (k + 1) / rows
                    q = [(x_f, ya0, z0), (x_f, yb0, z1), (x_f, yb1, z1), (x_f, ya1, z0)]
                    mb.poly(q, [(z0, ya0), (z1, yb0), (z1, yb1), (z0, ya1)], wall_mat, smooth=False, hint=(n_x, 0, 0))
        # Curved top closure strip connecting recessed infill top (x=-0.46..+0.46) up into arch soffit void
        for i in range(segs):
            z0 = zi_a + (zi_b - zi_a) * (i / segs)
            z1 = zi_a + (zi_b - zi_a) * ((i + 1) / segs)
            y0 = y_s + b * math.sqrt(max(0.0, 1.0 - (z0 / a) ** 2))
            y1 = y_s + b * math.sqrt(max(0.0, 1.0 - (z1 / a) ** 2))
            # inner strip along x -0.46..+0.46 flush slightly above infill line (under soffit, hidden from outside below)
            pass

    elif kind == "door":
        # Closed double iron/timber doors recessed at x in [-0.06, +0.06], height up to y_s (3.0m)
        dw_half = a - 0.04  # small clearance to jambs
        y_door_top = y_s - 0.04
        # Door core box
        mb.box((0.0, y_door_top * 0.5, 0.0), (0.12, y_door_top, 2 * dw_half), "mat_l185_door_wood")
        # Raised panels on both faces
        for sx in (-1.0, 1.0):
            xf = sx * 0.066
            for leaf_cz in (-a * 0.5, a * 0.5):
                for py, ph in ((0.55, 0.75), (1.55, 0.85), (2.45, 0.65)):
                    mb.box((xf, py, leaf_cz), (0.02, ph, dw_half * 0.72), "mat_l185_door_wood", bevel=0.008, seg=1)
            # Brass pull handles near centre meeting stile
            for hz in (-0.16, 0.16):
                mb.cyl_between((sx * 0.08, 1.05, hz), (sx * 0.08, 1.28, hz), 0.022, 8, "mat_l185_brass")
        # Centre astragal bar
        mb.box((0.0, y_door_top * 0.5, 0.0), (0.15, y_door_top, 0.06), "mat_l185_board_casing")
        # Arched fanlight above door up to ellipse curve: dark recessed glass panel + iron bars
        mb.box((0.0, y_s + b * 0.45, 0.0), (0.06, b * 0.95, 2 * a - 0.12), "mat_l185_board_back")
        # Fanlight vertical iron grille bars clipped to ellipse height
        z_bar = -a + 0.22
        while z_bar < a - 0.2:
            t_h = y_s + b * math.sqrt(max(0.0, 1.0 - (z_bar / a) ** 2))
            mb.cyl_between((0.0, y_s - 0.02, z_bar), (0.0, t_h - 0.03, z_bar), 0.018, 6, "mat_l185_roof_iron")
            z_bar += 0.24
        # Stone threshold sill
        mb.box((0.0, 0.015, 0.0), (1.26, 0.03, 2 * a + 0.1), "mat_l185_stone_string", bevel=0.006)

    return mb.finish(col, mats, zoo)


# ---- Boolean-built end screens (clean arch holes & soffits) ----

def extrude_profile_mesh(name: str, profile_xy: list, z0: float, z1: float, mat) -> bpy.types.Object:
    """Create closed prism from CCW/CW 2D profile in Godot X-Y extruded z0..z1 (Godot)."""
    # Use direct bmesh for arbitrary polygon (handles concave profile cleanly)
    bm = bmesh.new()
    v0 = [bm.verts.new(to_b((x, y, z0))) for (x, y) in profile_xy]
    v1 = [bm.verts.new(to_b((x, y, z1))) for (x, y) in profile_xy]
    n = len(profile_xy)
    # caps
    try:
        bm.faces.new(list(reversed(v0)))
        bm.faces.new(v1)
    except ValueError:
        pass
    for i in range(n):
        ni = (i + 1) % n
        try:
            bm.faces.new([v0[i], v0[ni], v1[ni], v1[i]])
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def arch_profile_pts(xc: float, y_base: float, half_w: float, y_spring: float, rise: float, segs: int = 28) -> list:
    """Closed 2D profile (x,y) for an arch opening with flat sill at y_base."""
    pts = [(xc - half_w, y_base), (xc + half_w, y_base)]
    for i in range(segs + 1):
        th = math.pi * i / segs  # 0 -> pi : +half_w -> -half_w along arc
        x = xc + half_w * math.cos(th)
        y = y_spring + rise * math.sin(th)
        pts.append((x, y))
    return pts


def apply_boolean_difference(base: bpy.types.Object, cutter: bpy.types.Object) -> None:
    mod = base.modifiers.new(name="cut_" + cutter.name, type="BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    if hasattr(mod, "material_mode"):
        mod.material_mode = "INDEX"
    bpy.context.view_layer.objects.active = base
    base.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    base.select_set(False)
    cutter_mesh = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if cutter_mesh is not None and cutter_mesh.users == 0:
        bpy.data.meshes.remove(cutter_mesh)


def sanitize_existing_object(obj: bpy.types.Object, zoo_loc) -> None:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    uvl = bm.loops.layers.uv.get("UVMap")
    if uvl is None:
        uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        uvs = [l[uvl].uv for l in f.loops]
        ok = False
        if len(uvs) == 3:
            a2 = abs((uvs[1].x - uvs[0].x) * (uvs[2].y - uvs[0].y) - (uvs[2].x - uvs[0].x) * (uvs[1].y - uvs[0].y))
            ok = a2 > 1e-8
        if not ok:
            ng = from_b(f.normal)
            an = (abs(ng[0]), abs(ng[1]), abs(ng[2]))
            for l in f.loops:
                g = from_b(l.vert.co)
                if an[0] >= an[1] and an[0] >= an[2]:
                    u, v = g[2], g[1]
                elif an[1] >= an[0] and an[1] >= an[2]:
                    u, v = g[0], g[2]
                else:
                    u, v = g[0], g[1]
                l[uvl].uv = (u * 0.5, 1.0 - v * 0.5)
    # NEVER call bmesh.ops.recalc_face_normals here: Builder.poly faces are unwelded per-face islands,
    # and recalc_face_normals flips isolated island windings relative to origin (causing see-through doors).
    # Builder.poly already orients winding via outward hint; Boolean/extrude inputs are already outward-oriented.
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    for p in obj.data.polygons:
        p.use_smooth = False
    try:
        obj.data.set_sharp_from_angle(math.radians(38.0))
    except TypeError:
        obj.data.set_sharp_from_angle(angle=math.radians(38.0))
    obj.data.update()
    obj.location = to_b(zoo_loc)


def build_terminus_screen(mats, col, zoo):
    # Local pivot (0,0,0) = centre of inner face plane -> world placement (0, 0, 18.0)
    # Local z runs 0 (inner face, facing -Z) to +0.8 (outer face)
    prof = [(-29.4, -1.4), (29.4, -1.4)]
    # Right outer vertical then right vault arc from theta=0 to pi? Build polygon CCW:
    # Start bottom-left -> bottom-right -> right side up -> right arch reversed (theta 0->pi goes from +29.4 to +0.6!) -> valley -> left arch (pi -> 0 goes -0.6 to -29.4? Let's order carefully CCW)
    prof = [(-29.4, -1.4), (29.4, -1.4), (29.4, Y_SPRING)]
    # right vault arc from x=+29.4 (theta=0 rel xc=15) to x=+0.6 (theta=pi rel xc=15)
    for i in range(1, 45):
        th = math.pi * i / 44.0
        prof.append((15.0 + R_SPAN * math.cos(th), Y_SPRING + R_SPAN * math.sin(th)))
    # valley point (-0.6, Y_SPRING) then left arc from theta=0? Left vault centred -15: x from -0.6 to -29.4 corresponds theta 0 -> pi
    prof.append((-0.6, Y_SPRING))
    for i in range(1, 45):
        th = math.pi * i / 44.0
        prof.append((-15.0 + R_SPAN * math.cos(th), Y_SPRING + R_SPAN * math.sin(th)))
    # closes back down (-29.4, -1.4)

    brick_m = mats["mat_l185_brick_wall"]
    base = extrude_profile_mesh("l185_terminus_screen", prof, 0.0, 0.8, brick_m)

    # Ensure slot 0 on base is brick material
    cutters = []
    # 2 giant semicircular lunette windows (sill y=6.6, radius 8.2 -> crown 14.8)
    for xc in VAULT_CENTERS_X:
        lp = arch_profile_pts(xc, 6.6, 8.2, 6.6, 8.2, segs=36)
        cutters.append(extrude_profile_mesh("cut_lunette", lp, -0.4, 1.2, brick_m))
    # Central main entrance arch door (half_w 2.2, springing 3.3 -> crown 5.5)
    cutters.append(extrude_profile_mesh("cut_door_c", arch_profile_pts(0.0, -0.2, 2.2, 3.3, 2.2, segs=24), -0.4, 1.2, brick_m))
    # Flanking entrance doorways at X = +-10.5 (half_w 1.5, springing 3.0 -> crown 4.5)
    for xc in (-10.5, 10.5):
        cutters.append(extrude_profile_mesh("cut_door_s", arch_profile_pts(xc, -0.2, 1.5, 3.0, 1.5, segs=24), -0.4, 1.2, brick_m))

    for c in cutters:
        apply_boolean_difference(base, c)

    # Add decorative material slots for applied frames on screen
    for mn in ("mat_l185_brick_voussoir", "mat_l185_stone_string", "mat_l185_roof_iron", "mat_l185_door_wood",
               "mat_l185_brass", "mat_l185_skylight_glass", "mat_l185_board_back"):
        if mn not in [m.name for m in base.data.materials if m]:
            base.data.materials.append(mats[mn])
    slot_of = {m.name: i for i, m in enumerate(base.data.materials) if m}

    # Build decorative applied geometry (voussoir rings, mullions, glazing, door leaves) with Builder -> merge via bmesh
    deco = Builder("l185_terminus_deco", mats)
    # Window voussoir rings + radial mullion bars + glass panes
    for xc in VAULT_CENTERS_X:
        # Ring of voussoirs built with custom helper on plane facing -Z:
        # Build radial wedge blocks around circle centred (xc, 6.6)
        r_in = 8.2
        r_out = 8.62
        n_v = 36
        for j in range(n_v):
            t0 = math.pi * j / n_v + 0.002
            t1 = math.pi * (j + 1) / n_v - 0.002
            x0i, y0i = xc + r_in * math.cos(t0), 6.6 + r_in * math.sin(t0)
            x1i, y1i = xc + r_in * math.cos(t1), 6.6 + r_in * math.sin(t1)
            x0o, y0o = xc + r_out * math.cos(t0), 6.6 + r_out * math.sin(t0)
            x1o, y1o = xc + r_out * math.cos(t1), 6.6 + r_out * math.sin(t1)
            zb0, zb1 = -0.09, 0.0  # proud on inner face (local z negative -> further into hall from z=0!)
            # Inner face toward hall is at local z = 0 facing -Z; place proud trim at z in [-0.09, 0.0]
            p = [(x0i, y0i), (x1i, y1i), (x1o, y1o), (x0o, y0o)]
            deco.poly([(x, y, zb0) for (x, y) in p], [(0, 0), (0.4, 0), (0.4, 0.3), (0, 0.3)], "mat_l185_brick_voussoir", smooth=False, hint=(0, 0, -1))
            deco.poly([(x, y, zb1) for (x, y) in reversed(p)], [(0, 0), (0, 1), (1, 1), (1, 0)], "mat_l185_brick_voussoir", smooth=False, hint=(0, 0, 1))
            # outer & inner & radial side seals via quads
            quad_3d = [((x0i, y0i, zb0), (x1i, y1i, zb0), (x1i, y1i, zb1), (x0i, y1i, zb1)), ((0, 0, 0),)]
            # build 4 side faces explicitly with hints
            corners = [(x0i, y0i), (x1i, y1i), (x1o, y1o), (x0o, y0o)]
            for k in range(4):
                ka, kb = corners[k], corners[(k + 1) % 4]
                mx, my = (ka[0] + kb[0]) * 0.5 - xc, (ka[1] + kb[1]) * 0.5 - 6.6
                q = [(ka[0], ka[1], zb0), (kb[0], kb[1], zb0), (kb[0], kb[1], zb1), (ka[0], ka[1], zb1)]
                deco.poly(q, [(0, 0), (0.3, 0), (0.3, 0.1), (0, 0.1)], "mat_l185_brick_voussoir", smooth=False, hint=(mx, my, 0))

        # Radial iron glazing bars on window plane (z = 0.42 mid-wall inside opening)
        z_glass = 0.42
        # horizontal sill transom beam at y=6.6
        deco.box((xc, 6.66, z_glass), (16.4, 0.12, 0.10), "mat_l185_roof_iron")
        for k in range(1, 12):
            th = math.pi * k / 12.0
            x_end = xc + 8.15 * math.cos(th)
            y_end = 6.6 + 8.15 * math.sin(th)
            mb_pts = [(xc + 0.3 * math.cos(th), 6.6 + 0.3 * math.sin(th), z_glass), (x_end, y_end, z_glass)]
            deco.tube_path(mb_pts, 0.052, 6, "mat_l185_roof_iron", cap_ends=True)
        # Concentric curved mullion ring bars at r = 3.0, 5.6
        for rr in (3.0, 5.6):
            pts = []
            for k in range(25):
                th = math.pi * k / 24.0
                pts.append((xc + rr * math.cos(th), 6.6 + rr * math.sin(th), z_glass))
            deco.tube_path(pts, 0.032, 6, "mat_l185_roof_iron", cap_ends=False)
        # Stone sill ledge under lunette
        deco.box((xc, 6.54, -0.08), (17.6, 0.18, 0.24), "mat_l185_stone_string", bevel=0.015)
        # Vertical springing jamb bars at x = xc +- 8.2 from y=6.6? Openings sill at 6.6 -> flat chord bottom, no vertical jambs.

        # Glass pane covering whole lunette (half-disc fan at z_glass + 0.03) with mat_l185_skylight_glass (cast_shadow off)
        c_g = (xc, 6.62, z_glass + 0.03)
        segs = 32
        for k in range(segs):
            t0 = math.pi * k / segs
            t1 = math.pi * (k + 1) / segs
            pa = (xc + 8.18 * math.cos(t0), 6.61 + 8.18 * math.sin(t0), z_glass + 0.03)
            pb = (xc + 8.18 * math.cos(t1), 6.61 + 8.18 * math.sin(t1), z_glass + 0.03)
            u0 = (math.cos(t0) + 1.0) * 0.5
            u1 = (math.cos(t1) + 1.0) * 0.5
            deco.poly([c_g, pa, pb], [(0.5, 0.5), (u0, 1.0 - math.sin(t0)), (u1, 1.0 - math.sin(t1))],
                      "mat_l185_skylight_glass", smooth=False, hint=(0, 0, -1))

    _fan_tmp_objects: list = []
    # Door leaves & frames inside the 3 arched door openings (closed!)
    door_defs = [(0.0, 2.2, 3.3, 2.2), (-10.5, 1.5, 3.0, 1.5), (10.5, 1.5, 3.0, 1.5)]
    for xc, hw_d, ys_d, rise_d in door_defs:
        # Fill top arch fan above rectangular door height with dark timber fanlight / recessed panel
        # Door leaf rectangular height y=0..ys_d, above springing glazed fanlight with bars
        door_z = 0.42
        # Two door leaves
        leaf_w = hw_d - 0.02
        for sgn in (-1.0, 1.0):
            lx = xc + sgn * (hw_d * 0.5)
            deco.box((lx, ys_d * 0.5, door_z), (leaf_w, ys_d, 0.10), "mat_l185_door_wood", bevel=0.01, seg=1)
            for s2 in (-1.0, 1.0):
                zf = door_z + s2 * 0.056
                for py, ph in ((0.62, 0.88), (1.85, 1.05), (ys_d - 0.38, 0.55)):
                    if py - ph * 0.5 > 0.05 and py + ph * 0.5 < ys_d - 0.04:
                        deco.box((lx, py, zf), (leaf_w * 0.72, ph, 0.016), "mat_l185_door_wood", bevel=0.006, seg=1)
            # brass handle
            hx = xc + sgn * 0.18
            deco.cyl_between((hx, 1.05, door_z - 0.08), (hx, 1.32, door_z - 0.08), 0.024, 8, "mat_l185_brass")
        # Centre meeting stile
        deco.box((xc, ys_d * 0.5, door_z), (0.06, ys_d, 0.14), "mat_l185_board_casing")
        # Solid dark arched tympanum above door leaves (no sky leak) + crisp iron fan bars in front of it
        fan_prof = arch_profile_pts(xc, ys_d - 0.02, hw_d - 0.03, ys_d, max(0.1, rise_d - 0.03), segs=20)
        f_ty = extrude_profile_mesh("l185_fan_tympanum_tmp", fan_prof, door_z - 0.06, door_z + 0.06, mats["mat_l185_board_back"])
        _fan_tmp_objects.append(f_ty)
        for k in range(1, 8):
            th = math.pi * k / 8.0
            pa = (xc + 0.06 * math.cos(th), ys_d + 0.06 * math.sin(th), door_z - 0.09)
            pb = (xc + (hw_d - 0.05) * math.cos(th), ys_d + (rise_d - 0.05) * math.sin(th), door_z - 0.09)
            deco.tube_path([pa, pb], 0.020, 6, "mat_l185_roof_iron", cap_ends=False)
    # Join solid fanlight tympanum prisms into base first (vertices already in local pivot coordinates)
    for f_obj in _fan_tmp_objects:
        for m in f_obj.data.materials:
            if m and m.name not in [mm.name for mm in base.data.materials if mm]:
                base.data.materials.append(m)
        bpy.ops.object.select_all(action="DESELECT")
        f_obj.select_set(True)
        base.select_set(True)
        bpy.context.view_layer.objects.active = base
        bpy.ops.object.join()

    # Merge deco mesh into base object via bmesh (preserving materials & UVs)
    deco_obj = deco.finish(col, mats, (0.0, 0.0, 0.0))  # temp at origin
    # Append deco materials into base before join so material slots preserved on join
    for m in deco_obj.data.materials:
        if m and m.name not in [mm.name for mm in base.data.materials if mm]:
            base.data.materials.append(m)
    # Join via bpy.ops.object.join (handles material remapping cleanly)
    bpy.ops.object.select_all(action="DESELECT")
    deco_obj.select_set(True)
    base.select_set(True)
    bpy.context.view_layer.objects.active = base
    bpy.ops.object.join()  # joins deco_obj into base, keeps base name & object transform

    # Move joined object into export collection & clean transform
    for c in list(base.users_collection):
        c.objects.unlink(base)
    col.objects.link(base)
    base.name = "l185_terminus_screen"
    base.data.name = "l185_terminus_screen"
    sanitize_existing_object(base, zoo)
    return base


def build_north_screen(mats, col, zoo):
    # Local pivot at inner face centre -> placed at (0, 0, -114.0); inner face at local z=0 facing +Z (south into hall)
    # Local z negative goes further north (-Z), tunnels extend to local z = -9m
    prof = [(-29.4, -1.45), (29.4, -1.45), (29.4, Y_SPRING)]
    for i in range(1, 45):
        th = math.pi * i / 44.0
        prof.append((15.0 + R_SPAN * math.cos(th), Y_SPRING + R_SPAN * math.sin(th)))
    prof.append((-0.6, Y_SPRING))
    for i in range(1, 45):
        th = math.pi * i / 44.0
        prof.append((-15.0 + R_SPAN * math.cos(th), Y_SPRING + R_SPAN * math.sin(th)))

    brick_m = mats["mat_l185_brick_wall"]
    base = extrude_profile_mesh("l185_north_screen", prof, -0.9, 0.0, brick_m)
    # Cut 6 track continuation portal arches (half_w 1.75, from y=-1.45 up to springing y=3.1, arch rise 1.5 -> apex 4.6)
    # Track centre X = +-6.9, +-15.0, +-23.1
    for tx in TRACK_CENTERS_X:
        c = extrude_profile_mesh("cut_trk", arch_profile_pts(tx, -1.5, 1.75, 3.1, 1.5, segs=24), -1.5, 0.5, brick_m)
        apply_boolean_difference(base, c)

    # Build dark brick-lined continuation tunnels behind screen for each track portal so depth recedes into black mist
    mb = Builder("l185_north_tunnels", mats)
    for tx in TRACK_CENTERS_X:
        # Tunnel inner walls at x = tx +- 1.78, floor y = -1.45, arch ceiling following same arch profile up to 4.62
        # Side walls from z_local = -0.85 down to -14.5 (deep dark continuation throat)
        for sgn in (-1.0, 1.0):
            xw = tx + sgn * 1.80
            cx = xw + sgn * 0.125
            mb.box((cx, 1.0, -7.675), (0.25, 4.9, 13.65), "mat_plenum_black")
        # Arch curved ceiling liner from z_local -14.5 to -0.85
        for i in range(20):
            t0 = math.pi * i / 20.0
            t1 = math.pi * (i + 1) / 20.0
            z0 = tx + 1.78 * math.cos(t0)
            z1 = tx + 1.78 * math.cos(t1)
            y0 = 3.1 + 1.52 * math.sin(t0)
            y1 = 3.1 + 1.52 * math.sin(t1)
            q = [(z0, y0, -14.5), (z1, y1, -14.5), (z1, y1, -0.85), (z0, y0, -0.85)]
            mb.poly(q, [(0, 0), (0.4, 0), (0.4, 1), (0, 1)], "mat_plenum_black", smooth=True, hint=(0, 3.1 - y0, tx - z0))
        # Far dark end cap at z_local = -14.5
        cap_pts = [(tx - 1.8, -1.45, -14.5), (tx + 1.8, -1.45, -14.5), (tx + 1.8, 3.1, -14.5), (tx - 1.8, 3.1, -14.5)]
        mb.poly(cap_pts, [(0, 1), (1, 1), (1, 0), (0, 0)], "mat_plenum_black", smooth=False, hint=(0, 0, 1))
        cap_fan_c = (tx, 3.1, -14.5)
        for i in range(16):
            t0 = math.pi * i / 16
            t1 = math.pi * (i + 1) / 16
            pa = (tx + 1.8 * math.cos(t0), 3.1 + 1.52 * math.sin(t0), -14.5)
            pb = (tx + 1.8 * math.cos(t1), 3.1 + 1.52 * math.sin(t1), -14.5)
            mb.poly([cap_fan_c, pa, pb], [(0.5, 0.5), (0, 1), (1, 1)], "mat_plenum_black", smooth=False, hint=(0, 0, 1))

    # Arch ring voussoirs around track portals on south face (local z = +0.08 proud toward +Z)
    for tx in TRACK_CENTERS_X:
        # simple ring wedges in X-Y plane at z in [0.0, 0.09]
        for j in range(19):
            t0 = math.pi * j / 19 + 0.004
            t1 = math.pi * (j + 1) / 19 - 0.004
            a_s, b_s = 1.75, 1.5
            pts4 = [
                (tx + a_s * math.cos(t0), 3.1 + b_s * math.sin(t0)),
                (tx + a_s * math.cos(t1), 3.1 + b_s * math.sin(t1)),
                (tx + (a_s + 0.26) * math.cos(t1), 3.1 + (b_s + 0.24) * math.sin(t1)),
                (tx + (a_s + 0.26) * math.cos(t0), 3.1 + (b_s + 0.24) * math.sin(t0)),
            ]
            mb.poly([(x, y, 0.08) for (x, y) in pts4], [(0, 0), (0.3, 0), (0.3, 0.2), (0, 0.2)], "mat_l185_brick_voussoir", smooth=False, hint=(0, 0, 1))

    # Merge into base via join
    tmp_obj = mb.finish(col, mats, (0.0, 0.0, 0.0))
    for m in tmp_obj.data.materials:
        if m and m.name not in [mm.name for mm in base.data.materials if mm]:
            base.data.materials.append(m)
    bpy.ops.object.select_all(action="DESELECT")
    tmp_obj.select_set(True)
    base.select_set(True)
    bpy.context.view_layer.objects.active = base
    bpy.ops.object.join()
    for c in list(base.users_collection):
        c.objects.unlink(base)
    col.objects.link(base)
    base.name = "l185_north_screen"
    base.data.name = "l185_north_screen"
    sanitize_existing_object(base, zoo)
    return base


# ============================================================================
# 3. PLATFORMS, TRACKS, BUFFER STOPS, BENCHES, RAILINGS, SIGNAGE, CLOCK
# ============================================================================

def build_platform_strip(mats, col, zoo):
    # Pivot at platform start (z=0 local) -> placed at (platform_x, 0, +12.0), local z from 0 to -126
    mb = Builder("l185_platform_strip", mats)
    hw = 2.25
    L = PLATFORM_LEN
    zc = -L * 0.5
    # Clean exact partition:
    # 1) base slab y in [-1.36, -0.04], width 4.5m, sides in platform brick
    mb.box((0.0, -0.70, zc), (4.5, 1.32, L), "mat_l185_platform_side")
    # 2) inner field box between coping strips y in [-0.04, 0.0], width 3.6m, top in York stone
    cop_w = 0.45
    inner_hw = hw - cop_w  # 1.80
    mb.box((0.0, -0.02, zc), (2 * inner_hw, 0.04, L), "mat_l185_platform_side",
           face_mats={"+Y": "mat_l185_york_stone"}, skip_dirs=())

    # Individual bevelled coping slabs (105 slabs per side, 1.2m pitch, 6mm joints) at y in [-0.04, 0.0]
    n_slab = 105
    for i in range(n_slab):
        z0 = -1.2 * i
        z1 = z0 - 1.2
        zs = z0 - 0.003
        ze = z1 + 0.003
        zmid = (zs + ze) * 0.5
        zlen = zs - ze
        for sgn in (-1.0, 1.0):
            xc = sgn * (inner_hw + cop_w * 0.5)
            mb.box((xc, -0.02, zmid), (cop_w, 0.04, zlen), "mat_l185_coping_stone", bevel=0.004, seg=1)

    # Safety lines: 0.10m wide faded yellow stripe centred 0.80m from platform edge -> x = +- (2.25 - 0.80) = +-1.45
    for sgn in (-1.0, 1.0):
        xs = sgn * 1.45
        w = 0.10
        mb.quad((xs - w * 0.5, 0.0015, 0.0), (xs + w * 0.5, 0.0015, 0.0),
                (xs + w * 0.5, 0.0015, -L), (xs - w * 0.5, 0.0015, -L), "mat_l185_safety_line",
                uvs=[(0, 0), (1, 0), (1, L), (0, L)], hint=(0, 1, 0))

    # Underside seal plate at y = -1.40
    mb.box((0.0, -1.42, zc), (4.5, 0.05, L), "mat_plenum_black")
    return mb.finish(col, mats, zoo)


def rail_profile():
    # (x_offset_from_rail_center, y_offset_from_sleeper_top) CCW
    return [
        (0.070, 0.000), (0.070, 0.018), (0.010, 0.032), (0.010, 0.118), (0.035, 0.124),
        (0.035, 0.140), (0.024, 0.145), (-0.024, 0.145), (-0.035, 0.140), (-0.035, 0.124),
        (-0.010, 0.118), (-0.010, 0.032), (-0.070, 0.018), (-0.070, 0.000),
    ]


def build_track_corridor(mats, col, zoo):
    # Pivot at track centre X, world platform Y=0 reference, z from 0 to -126 (place at (track_x, 0, +12))
    mb = Builder("l185_track_corridor", mats)
    L = PLATFORM_LEN
    # Ballast trapezoid cross-section from x=-1.8..+1.8 (3.6m corridor) with sloped shoulders
    xs = [-1.8, -1.05, 1.05, 1.8]
    ys = [-1.32, -1.20, -1.20, -1.32]
    # Build top surface strips between profile points
    for i in range(len(xs) - 1):
        q = [(xs[i], ys[i], 0.0), (xs[i + 1], ys[i + 1], 0.0),
             (xs[i + 1], ys[i + 1], -L), (xs[i], ys[i], -L)]
        mb.subdiv_quad(q[0], q[1], q[2], q[3], "mat_l185_ballast", max_step=6.0, hint=(0, 1, 0))
    # Solid sub-ballast under-box sealing to track bed foundation
    mb.box((0.0, -1.42, -L * 0.5), (3.6, 0.36, L), "mat_plenum_black", skip_dirs=("+Y",))

    # Sleeper boxes & rail chairs (visual merged into shared GLB; physics is one flat corridor box at sleeper top y=-1.06)
    step = 0.65
    n_sleep = 194
    prof = rail_profile()
    for i in range(n_sleep):
        zc = -0.35 - step * i
        if zc < -L + 0.2:
            break
        mb.box((0.0, -1.14, zc), (2.50, 0.16, 0.24), "mat_l185_wood_dark")
        # Chairs at rail positions x = +-0.7525
        for sgn in (-1.0, 1.0):
            xr = sgn * 0.7525
            mb.box((xr, -1.048, zc), (0.23, 0.024, 0.22), "mat_l185_rail_rust")

    # Continuous I-section rails extruded along Z (rail top at -1.06 + 0.145 = -0.915 exact!)
    for sgn in (-1.0, 1.0):
        xr = sgn * 0.7525
        n_p = len(prof)
        ring_z0 = [(xr + px, -1.06 + py, 0.0) for (px, py) in prof]
        ring_z1 = [(xr + px, -1.06 + py, -L) for (px, py) in prof]
        c_mid = (xr, -1.06 + 0.07, -L * 0.5)
        for j in range(n_p):
            nj = (j + 1) % n_p
            p0, p1 = ring_z0[j], ring_z0[nj]
            p2, p3 = ring_z1[nj], ring_z1[j]
            pm = vscale(vadd(vadd(p0, p1), vadd(p2, p3)), 0.25)
            hint = (pm[0] - xr, pm[1] - (-1.06 + 0.065), 0.0)
            avg_py = (prof[j][1] + prof[nj][1]) * 0.5
            # Shiny polished running surface & inner/outer head sides; rusty web & foot
            m_r = "mat_l185_steel_polished" if avg_py >= 0.122 else "mat_l185_rail_rust"
            mb.poly([p0, p1, p2, p3], [(0, L), (0.05, L), (0.05, 0), (0, 0)], m_r, smooth=False, hint=hint)
        # End caps at z=0 and z=-L
        for zz, hz in ((0.0, 1.0), (-L, -1.0)):
            for j in range(n_p):
                nj = (j + 1) % n_p
                mb.poly([(xr, -1.06 + 0.07, zz), (xr + prof[j][0], -1.06 + prof[j][1], zz),
                         (xr + prof[nj][0], -1.06 + prof[nj][1], zz)], [(0.5, 0.5), (0, 0), (1, 0)],
                        "mat_l185_rail_rust", smooth=False, hint=(0, 0, hz))

    return mb.finish(col, mats, zoo)


def build_buffer_stop(mats, col, zoo):
    # Pivot at track centre, local Y=0 = rail top (placed at y=-0.915 world)
    mb = Builder("l185_buffer_stop", mats)
    # Heavy red horizontal crossbeam facing +Z (toward concourse)
    mb.box((0.0, 0.86, 0.0), (2.30, 0.34, 0.34), "mat_l185_buffer_red", bevel=0.025)
    # White/red diagonal warning stripes on front face (z = +0.172)
    n_strip = 7
    for i in range(n_strip):
        xs = -0.90 + i * 0.30
        # simple alternating square blocks angled via wedge_box
        m = "mat_l185_coach_white" if i % 2 == 0 else "mat_l185_buffer_red"
        mb.wedge_box((xs, 0.86, 0.174), (0.28, 0.24, 0.01), math.radians(32.0), m)
    # Twin round buffers extending toward +Z with polished steel faces
    for sgn in (-1.0, 1.0):
        bx = sgn * 0.78
        mb.cyl_between((bx, 0.86, 0.15), (bx, 0.86, 0.46), 0.15, 14, "mat_l185_underframe", cap_mat="mat_l185_steel_polished")
        # Sloped A-frame legs from rail to crossbeam
        mb.cyl_between((sgn * 0.85, 0.02, 0.75), (sgn * 0.85, 0.78, -0.05), 0.075, 8, "mat_l185_underframe")
        mb.cyl_between((sgn * 0.85, 0.02, -0.85), (sgn * 0.85, 0.78, -0.05), 0.075, 8, "mat_l185_underframe")
        # Rail clamps / base plates
        mb.box((sgn * 0.80, 0.03, 0.05), (0.24, 0.06, 1.85), "mat_l185_underframe")
    # Central hydraulic damper cylinder
    mb.cyl_between((0.0, 0.80, -0.35), (0.0, 0.80, 0.30), 0.10, 12, "mat_l185_underframe")
    return mb.finish(col, mats, zoo)


def build_platform_bench(mats, col, zoo):
    # Pivot on platform floor (0,0,0), length 2.2m along X
    mb = Builder("l185_platform_bench", mats)
    # Timber seat slats (5)
    for i in range(5):
        z = -0.22 + i * 0.10
        mb.box((0.0, 0.45, z), (2.14, 0.032, 0.088), "mat_l185_wood_warm", bevel=0.006, seg=1)
    # Backrest slats tilted slightly (4)
    for i in range(4):
        y = 0.58 + i * 0.095
        z = -0.25 - i * 0.024
        mb.wedge_box((0.0, y, z), (2.14, 0.075, 0.028), 0.0, "mat_l185_wood_warm")
    # Cast-iron end frames & middle leg
    for x_leg in (-1.02, 0.0, 1.02):
        mb.box((x_leg, 0.22, -0.20), (0.06, 0.44, 0.06), "mat_l185_roof_iron", bevel=0.01)
        mb.box((x_leg, 0.22, 0.20), (0.06, 0.44, 0.06), "mat_l185_roof_iron", bevel=0.01)
        mb.box((x_leg, 0.42, 0.0), (0.07, 0.05, 0.54), "mat_l185_roof_iron", bevel=0.01)
        # Back upright tilted
        mb.wedge_box((x_leg, 0.64, -0.27), (0.06, 0.55, 0.05), 0.0, "mat_l185_roof_iron")
        # Curved armrest on outer legs
        if abs(x_leg) > 0.5:
            pts = [(x_leg, 0.64, 0.24), (x_leg, 0.65, 0.10), (x_leg, 0.66, -0.06), (x_leg, 0.68, -0.24)]
            mb.tube_path(pts, 0.024, 8, "mat_l185_roof_iron")
            mb.cyl_between((x_leg, 0.45, 0.22), (x_leg, 0.64, 0.24), 0.02, 8, "mat_l185_roof_iron")
    return mb.finish(col, mats, zoo)


def build_railing(mats, col, zoo):
    # 2.4m long wrought-iron safety railing, local bottom y=0
    mb = Builder("l185_end_railing", mats)
    mb.cyl_between((-1.2, 1.05, 0.0), (1.2, 1.05, 0.0), 0.028, 8, "mat_l185_roof_iron")
    mb.cyl_between((-1.2, 0.52, 0.0), (1.2, 0.52, 0.0), 0.020, 8, "mat_l185_roof_iron")
    for x in (-1.18, -0.6, 0.0, 0.6, 1.18):
        mb.cyl_between((x, 0.0, 0.0), (x, 1.08, 0.0), 0.026, 8, "mat_l185_roof_iron")
        if abs(x) < 1.0:
            mb.cyl_between((x, 0.08, 0.0), (x, 1.02, 0.0), 0.012, 6, "mat_l185_roof_iron")
    # Vertical pickets between posts
    for k in range(-10, 11):
        if k % 5 == 0:
            continue
        x = k * 0.12
        mb.cyl_between((x, 0.05, 0.0), (x, 1.02, 0.0), 0.010, 5, "mat_l185_roof_iron", cap_ends=False) if False else None
        mb.cyl_between((x, 0.05, 0.0), (x, 1.02, 0.0), 0.010, 5, "mat_l185_roof_iron")
    return mb.finish(col, mats, zoo)


def build_splitflap_board(name: str, face_mat: str, mats, col, zoo):
    # Pivot at exact centre of 48x20 flap grid. Front face normal +Z.
    mb = Builder(name, mats)
    W_g = 48 * 0.096   # 4.608
    H_g = 20 * 0.1152  # 2.304
    cw = W_g / 38.0
    chh = H_g / 20.0
    z_flap = 0.140
    z_backing = 0.115

    # Dark rear casing box & black backing front surface behind flap gaps
    mb.box((0.0, 0.31, -0.04), (4.92, 3.14, 0.28), "mat_l185_board_casing",
           face_mats={"+Z": "mat_l185_board_back"}, bevel=0.015, seg=1)
    # Note back box spans z [-0.18, +0.10]; front bezel rails run z [0.10..0.175]

    # Frame bezel rails (4 bars around face opening x in [-2.304,2.304], y in [-1.152, 1.80])
    # Left & right rails
    mb.box((-2.382, 0.31, 0.137), (0.156, 3.14, 0.075), "mat_l185_board_casing", bevel=0.01, seg=1)
    mb.box((2.382, 0.31, 0.137), (0.156, 3.14, 0.075), "mat_l185_board_casing", bevel=0.01, seg=1)
    # Bottom rail (y in [-1.26, -1.152]) and top rail above clock strip (y in [1.80, 1.88])
    mb.box((0.0, -1.206, 0.137), (4.92, 0.108, 0.075), "mat_l185_board_casing", bevel=0.008, seg=1)
    mb.box((0.0, 1.84, 0.137), (4.92, 0.08, 0.075), "mat_l185_board_casing", bevel=0.008, seg=1)
    # Divider trim between flap rows and header strips
    mb.box((0.0, 1.162, 0.145), (4.64, 0.02, 0.04), "mat_l185_board_casing")
    mb.box((0.0, 1.44, 0.145), (4.64, 0.025, 0.04), "mat_l185_board_casing")

    # Individual half-flap quads with true physical gaps (top & bottom halves of each character cell)
    for r in range(20):
        row_top_y = H_g * 0.5 - r * chh  # y of top edge of row r
        for c in range(38):
            x_left = -W_g * 0.5 + c * cw
            x_right = x_left + cw
            gap_x = 0.0018  # 1.8mm half-gap -> 3.6mm total dark vertical seam
            gap_y = 0.0018
            xa, xb = x_left + gap_x, x_right - gap_x
            # top half: y from mid+gap to row_top-gap
            y_top0 = row_top_y - gap_y
            y_mid1 = row_top_y - chh * 0.5 + gap_y
            # bottom half
            y_bot0 = row_top_y - chh + gap_y
            y_mid0 = row_top_y - chh * 0.5 - gap_y

            u0 = (c + gap_x / cw) / 38.0
            u1 = (c + 1.0 - gap_x / cw) / 38.0

            # Deterministic defect tilt on ~1.2% of half flaps (protruding slightly into room)
            hval = math.sin((c * 12.9898 + r * 78.233) * 43758.5453)
            frac = abs(hval - math.floor(hval))
            dz_top = 0.0
            dz_bot = 0.0
            if frac < 0.012:
                dz_bot = 0.007
            elif frac > 0.992:
                dz_top = 0.006

            v_row_top = float(r) / 20.0
            v_row_bot = float(r + 1) / 20.0
            # Top quad: CCW seen from +Z -> p0 bottom-left etc.; UV v smaller at top!
            t_pts = [(xa, y_mid1, z_flap + dz_top), (xb, y_mid1, z_flap + dz_top),
                     (xb, y_top0, z_flap), (xa, y_top0, z_flap)]
            t_uv = [(u0, (v_row_top + v_row_bot) * 0.5), (u1, (v_row_top + v_row_bot) * 0.5), (u1, v_row_top), (u0, v_row_top)]
            mb.poly(t_pts, t_uv, face_mat, smooth=False, hint=(0, 0, 1))

            b_pts = [(xa, y_bot0, z_flap), (xb, y_bot0, z_flap),
                     (xb, y_mid0, z_flap + dz_bot), (xa, y_mid0, z_flap + dz_bot)]
            b_uv = [(u0, v_row_bot), (u1, v_row_bot), (u1, (v_row_top + v_row_bot) * 0.5), (u0, (v_row_top + v_row_bot) * 0.5)]
            mb.poly(b_pts, b_uv, face_mat, smooth=False, hint=(0, 0, 1))

    # Column titles backing flap strip (y in [1.18, 1.42]) & clock strip (y in [1.46, 1.78])
    for (ya, yb) in ((1.19, 1.425), (1.47, 1.78)):
        # Fine flap strips every 0.096m matching columns (48 strips)
        for c in range(38):
            xa = -W_g * 0.5 + c * cw + 0.0015
            xb = xa + cw - 0.003
            ymid = (ya + yb) * 0.5
            mb.quad((xa, ymid + 0.0012, z_flap), (xb, ymid + 0.0012, z_flap), (xb, yb - 0.001, z_flap), (xa, yb - 0.001, z_flap),
                    "mat_l185_board_back", uvs=[(0, 0.5), (1, 0.5), (1, 0), (0, 0)], hint=(0, 0, 1))
            mb.quad((xa, ya + 0.001, z_flap), (xb, ya + 0.001, z_flap), (xb, ymid - 0.0012, z_flap), (xa, ymid - 0.0012, z_flap),
                    "mat_l185_board_back", uvs=[(0, 1), (1, 1), (1, 0.5), (0, 0.5)], hint=(0, 0, 1))

    # Rear service access panel & ventilation louvres on casing back (z < -0.18, facing -Z)
    mb.box((0.0, 0.31, -0.185), (4.55, 2.85, 0.02), "mat_l185_board_casing", bevel=0.01, seg=1)
    for bay_x in (-1.35, 0.0, 1.35):
        # access door outline frame bars proud on back
        for dz_l in range(14):
            yy = -0.75 + dz_l * 0.15
            mb.box((bay_x, yy, -0.202), (1.05, 0.045, 0.02), "mat_l185_roof_iron")
        for sx in (-0.56, 0.56):
            mb.box((bay_x + sx, 0.2, -0.20), (0.03, 2.2, 0.016), "mat_l185_roof_iron")
    # Amber electrical caution plate on rear
    mb.box((0.0, 1.18, -0.205), (0.62, 0.24, 0.012), "mat_l185_train_yellow")

    return mb.finish(col, mats, zoo)


def build_platform_sign(mats, col, zoo):
    # Double-sided enamel number plate, local centre (0,0,0), width 0.98m, height 0.50m
    mb = Builder("l185_platform_sign", mats)
    mb.box((0.0, 0.0, 0.0), (0.99, 0.51, 0.05), "mat_l185_board_casing", bevel=0.008, seg=1)
    # Front +Z quad (viewer's left is -X -> u=0 at -X)
    mb.quad((-0.485, -0.2425, 0.026), (0.485, -0.2425, 0.026), (0.485, 0.2425, 0.026), (-0.485, 0.2425, 0.026),
            "mat_l185_sign_default", uvs=[(0, 1), (1, 1), (1, 0), (0, 0)], hint=(0, 0, 1))
    # Back -Z quad (viewer looking +Z has right = -X -> u=0 at +X)
    mb.quad((0.485, -0.2425, -0.026), (-0.485, -0.2425, -0.026), (-0.485, 0.2425, -0.026), (0.485, 0.2425, -0.026),
            "mat_l185_sign_default", uvs=[(0, 1), (1, 1), (1, 0), (0, 0)], hint=(0, 0, -1))
    return mb.finish(col, mats, zoo)


def build_wall_sign(mats, col, zoo):
    # Wall-mounted enamel sign (1.20m x 0.45m) facing +Z, back box included
    mb = Builder("l185_wall_sign", mats)
    mb.box((0.0, 0.0, -0.012), (1.24, 0.47, 0.024), "mat_l185_board_casing", bevel=0.006, seg=1)
    mb.quad((-0.60, -0.225, 0.0015), (0.60, -0.225, 0.0015), (0.60, 0.225, 0.0015), (-0.60, 0.225, 0.0015),
            "mat_l185_sign_default", uvs=[(0, 1), (1, 1), (1, 0), (0, 0)], hint=(0, 0, 1))
    return mb.finish(col, mats, zoo)


def build_station_clock(mats, col, zoo):
    # Pivot at clock centre; clock face normal +Z; drum radius 0.72m (diameter 1.44m)
    mb = Builder("l185_station_clock", mats)
    # Drum casing cylinder along Z from z=-0.12 to z=+0.10
    mb.cyl_between((0.0, 0.0, -0.12), (0.0, 0.0, 0.10), 0.74, 36, "mat_l185_clock_case", cap_mat="mat_l185_clock_case")
    # Raised bezel ring at z = +0.11
    ring_pts = []
    for k in range(37):
        a = 2.0 * math.pi * k / 36.0
        ring_pts.append((0.73 * math.cos(a), 0.73 * math.sin(a), 0.11))
    mb.tube_path(ring_pts, 0.032, 8, "mat_l185_clock_case", closed_loop=True, cap_ends=False)
    # Dial disc at z = +0.105 with UV circle mapping (u = 0.5 + x/diam, v = 0.5 - y/diam)
    c = (0.0, 0.0, 0.105)
    d = 1.40  # dial image maps [-0.70..+0.70] onto [0..1] UV
    segs = 48
    for i in range(segs):
        t0 = 2.0 * math.pi * i / segs
        t1 = 2.0 * math.pi * (i + 1) / segs
        pa = (d * 0.5 * math.cos(t0), d * 0.5 * math.sin(t0), 0.105)
        pb = (d * 0.5 * math.cos(t1), d * 0.5 * math.sin(t1), 0.105)
        uv_c = (0.5, 0.5)
        uv_a = (0.5 + 0.5 * math.cos(t0), 0.5 - 0.5 * math.sin(t0))
        uv_b = (0.5 + 0.5 * math.cos(t1), 0.5 - 0.5 * math.sin(t1))
        mb.poly([c, pa, pb], [uv_c, uv_a, uv_b], "mat_l185_clock_face", smooth=False, hint=(0, 0, 1))
    return mb.finish(col, mats, zoo)


# ============================================================================
# 4. BOGIES & TRAIN BODIES (HST, Deltic, Mk coaches - exterior & enterable interior)
# ============================================================================

def build_bogie(name: str, three_axle: bool, mats, col, zoo):
    # Pivot (0,0,0) at rail-top height on track centre. Wheels tangent to y=0!
    mb = Builder(name, mats)
    wz = [-1.8, 0.0, 1.8] if three_axle else [-1.25, 1.25]
    r_w = 0.50 if three_axle else 0.46
    y_ax = r_w
    length = (max(wz) - min(wz)) + 1.3

    for z in wz:
        # Wheelsets: wheels on rails at x = +-0.7525
        for sgn in (-1.0, 1.0):
            # shiny tread cylinder (side steel, inner/outer caps dark)
            mb.cyl_between((sgn * (0.7525 - 0.06), y_ax, z), (sgn * (0.7525 + 0.06), y_ax, z),
                           r_w, 20, "mat_l185_wheel_steel", cap_mat="mat_l185_underframe")
            # inner flange ring
            fx = sgn * (0.7525 - 0.075 if sgn > 0 else 0.7525 - 0.075)
            # Build flange explicitly on inner side facing track centre
            x_in = sgn * (0.7525 - 0.065)
            x_out = sgn * (0.7525 - 0.045)
            mb.cyl_between((x_in, y_ax, z), (x_out, y_ax, z), r_w + 0.025, 20, "mat_l185_underframe")
        # axle bar
        mb.cyl_between((-0.80, y_ax, z), (0.80, y_ax, z), 0.065, 10, "mat_l185_underframe")

    # Bogie side frames & axleboxes & springs
    for sgn in (-1.0, 1.0):
        x_f = sgn * 0.96
        mb.box((x_f, y_ax + 0.05, 0.0), (0.16, 0.24, length - 0.4), "mat_l185_underframe", bevel=0.03)
        for z in wz:
            mb.box((sgn * 0.92, y_ax, z), (0.26, 0.28, 0.30), "mat_l185_underframe", bevel=0.03)
            # spring pack cylinders above axlebox
            for dz in (-0.09, 0.09):
                mb.cyl_between((sgn * 0.92, y_ax + 0.16, z + dz), (sgn * 0.92, y_ax + 0.36, z + dz), 0.075, 10, "mat_l185_underframe")
        # top bolster beam meeting car underframe at y = 0.88
        mb.box((0.0, 0.78, 0.0), (2.05, 0.20, 0.72), "mat_l185_underframe", bevel=0.02)

    return mb.finish(col, mats, zoo)


def bogie_meshes_on_car(mb: Builder, bogie_z_list: list):
    # Instead of duplicating bogies in coach GLB, prefab builder instances bogie GLBs at these Z positions.
    # Add underframe chassis & equipment boxes here so car underbody is solid and connects to bogie top (0.88).
    pass


def build_coach_underframe(mb: Builder, L: float):
    # Chassis frame y 0.86..1.06
    mb.box((0.0, 0.96, 0.0), (2.50, 0.20, L - 0.3), "mat_l185_underframe")
    # Equipment boxes between bogies (fuel/battery/compressor tanks)
    for zc, ln in ((-3.8, 3.2), (0.0, 3.6), (3.8, 3.2)):
        mb.box((0.0, 0.72, zc), (1.95, 0.46, ln), "mat_l185_underframe", bevel=0.04)
    # Battery boxes / air tanks (small cylinders along X under solebar)
    for zc in (-6.2, 6.2):
        mb.cyl_between((-0.85, 0.78, zc), (0.85, 0.78, zc), 0.16, 12, "mat_l185_underframe")


def coach_cross_section(half_w: float = 1.37, inset_scale: float = 1.0) -> list:
    # Returns CCW cross-section points (x, y) with profile y breaks matched to BR blue/grey livery bands
    hw = half_w
    # Start bottom-left and proceed up left side, over roof, down right side -> CCW in X-Y? Let's let hint handle orientation.
    pts = [
        (-1.26 * inset_scale, 1.06),
        (-hw * 0.985 * inset_scale, 1.18),
        (-hw * inset_scale, 1.45),
        (-hw * inset_scale, 1.72),
        (-hw * inset_scale, 1.80),
        (-hw * inset_scale, 2.76),
        (-hw * inset_scale, 2.86),
        (-1.33 * inset_scale, 3.08),
        (-1.25 * inset_scale, 3.28),
        (-1.10 * inset_scale, 3.46),
        (-0.88 * inset_scale, 3.61),
        (-0.58 * inset_scale, 3.72),
        (-0.25 * inset_scale, 3.77),
        (0.0, 3.78 * inset_scale + (1.0 - inset_scale) * 0.0),
        (0.25 * inset_scale, 3.77),
        (0.58 * inset_scale, 3.72),
        (0.88 * inset_scale, 3.61),
        (1.10 * inset_scale, 3.46),
        (1.25 * inset_scale, 3.28),
        (1.33 * inset_scale, 3.08),
        (hw * inset_scale, 2.86),
        (hw * inset_scale, 2.76),
        (hw * inset_scale, 1.80),
        (hw * inset_scale, 1.72),
        (hw * inset_scale, 1.45),
        (hw * 0.985 * inset_scale, 1.18),
        (1.26 * inset_scale, 1.06),
    ]
    return pts


def coach_livery_mat(j: int, avg_y: float, pts_len: int) -> str:
    # j is segment index between profile[j] and profile[j+1]
    # Left side segments: 0(-1.26..-1.35 bottom),1,2(lower skirt <1.72), 3(stripe 1.72..1.80), 4(window grey 1.80..2.76), 5(cant blue 2.76..2.86), >=6 roof curve until right cant band
    # Identify symmetric roof indices: profile has 28 pts; segments 6..19 are roof (2.86 up over top down to 2.86 right), segment 19? Let's compute via avg_y and horizontal position:
    # Simpler robust: by profile segment indices from symmetric layout
    # indices:
    # 0: bottom edge, 1: lower bevel, 2: skirt, 3: white stripe, 4: grey band, 5: blue cant,
    # 6..18: roof curve (13 segments? let's count from array length)
    return None


def build_coach_body_exterior(mb: Builder, L: float, hst_style: bool, colliders: list | None = None,
                              enterable: bool = False, seats_and_furn=False):
    # Build car shell with precise BR blue & grey band segments + doors/windows.
    # Exterior shell loft excluding flat side window/door band which is built with holes below:
    # Build cross-section ring strips: lower body y 1.06..1.80 (loft full ring? If full ring loft we'd fill side holes.)
    # Clean approach: build floor slab, roof shell loft (only y>=2.76 ring arc from left top to right top),
    # side walls via wall_rect_holes with livery material by height slice, end walls with gangway holes!

    z0, z1 = -L * 0.5, L * 0.5
    door_holes = []
    if enterable:
        for dz in COACH_DOOR_Z:
            door_holes.append((dz - COACH_DOOR_W * 0.5, dz + COACH_DOOR_W * 0.5, COACH_FLOOR_Y, COACH_DOOR_HEAD_Y))

    # Windows: 7 saloon windows between z=-8.425..+8.425 at pitch 2.55 (width 1.55, opening height y=1.86..2.68)
    win_z_centers = [-7.65 + 2.55 * k for k in range(7)]
    win_holes = [(wc - 0.775, wc + 0.775, 1.86, 2.68) for wc in win_z_centers]
    # Vestibule side small windows next to doors? Keep door side lights simple: door leaf glass panels only.
    # Non-enterable coaches also get closed door outlines (rectangular recess seam strips) on vestibule positions.

    all_holes = door_holes + win_holes
    # Build side walls x in [+-1.27, +-1.37] using wall_rect_holes with slice-specific livery materials!
    # Extend y cuts to include livery breaks 1.06,1.72,1.80,2.76,2.86 so each slice gets uniform material.
    ys = sorted(set([1.06, 1.72, 1.80, 2.86, 3.06] + [h[2] for h in all_holes] + [h[3] for h in all_holes]))
    # Use custom loop over horizontal slices so outer material matches livery band exactly
    for sgn in (-1.0, 1.0):
        x_outer = sgn * COACH_HALF_W
        x_inner = sgn * COACH_INNER_HALF_W
        xc = (x_outer + x_inner) * 0.5
        xt = abs(x_outer - x_inner)
        for i in range(len(ys) - 1):
            ya, yb = ys[i], ys[i + 1]
            if yb - ya < 1e-4:
                continue
            ymid = (ya + yb) * 0.5
            active = []
            for h in all_holes:
                if h[2] <= ymid <= h[3]:
                    active.append((h[0], h[1]))
            active.sort()
            merged = []
            for a in active:
                if a[1] - a[0] < 1e-4:
                    continue
                if not merged or a[0] > merged[-1][1] + 1e-4:
                    merged.append([a[0], a[1]])
                else:
                    merged[-1][1] = max(merged[-1][1], a[1])
            spans = []
            cur = z0
            for a in merged:
                if a[0] > cur + 1e-4:
                    spans.append((cur, a[0]))
                cur = max(cur, a[1])
            if z1 > cur + 1e-4:
                spans.append((cur, z1))

            if ymid < 1.72:
                m_out = "mat_l185_br_blue"
            elif ymid < 1.80:
                m_out = "mat_l185_coach_white"
            elif ymid < 2.76:
                m_out = "mat_l185_ic_grey"
            else:
                m_out = "mat_l185_br_blue"  # cant band 2.76..2.86 and above header

            for (za, zb) in spans:
                mb.box((xc, ymid, (za + zb) * 0.5), (xt, yb - ya, zb - za), m_out,
                       face_mats={
                           ("+X" if sgn > 0 else "-X"): m_out,
                           ("-X" if sgn > 0 else "+X"): "mat_l185_coach_wall",
                       })

    # Window glass & rubber frames + reveals (all windows, both enterable and ext)
    for wc in win_z_centers:
        for sgn in (-1.0, 1.0):
            xg = sgn * (COACH_HALF_W - 0.018)
            # glass pane slightly inside outer surface (cast_shadow off via window_glass naming in prefab)
            mb.box((xg, 2.27, wc), (0.006, 0.80, 1.53), "mat_l185_window_glass", skip_dirs=("+Y", "-Y", "+Z", "-Z"))
            # Rubber gasket border strips around window perimeter on outer face
            xr = sgn * (COACH_HALF_W + 0.003)
            for yy in (1.86, 2.68):
                mb.box((xr, yy, wc), (0.014, 0.025, 1.56), "mat_l185_rubber")
            for zz in (wc - 0.775, wc + 0.775):
                mb.box((xr, 2.27, zz), (0.014, 0.84, 0.025), "mat_l185_rubber")
            # Cream interior window sill ledge
            mb.box((sgn * (COACH_INNER_HALF_W - 0.03), 1.84, wc), (0.07, 0.035, 1.58), "mat_l185_coach_wood")

    # End walls with central gangway opening (width 0.96, height from floor 1.14 to 3.24)
    for zend, nz_sign in ((z0, -1.0), (z1, 1.0)):
        holes = [(-0.48, 0.48, COACH_FLOOR_Y, 3.24)]
        # Build end wall from y=1.06 to 3.55 flat around hole (roof curve caps above 3.06 handled by roof shell)
        ys_end = sorted(set([1.06, 1.72, 1.80, 2.76, 2.86, 3.06, 3.48, COACH_FLOOR_Y, 3.24]))
        ys_end = [y for y in ys_end if 1.06 - 1e-4 <= y <= 3.48 + 1e-4]
        for i in range(len(ys_end) - 1):
            ya, yb = ys_end[i], ys_end[i + 1]
            if yb - ya < 1e-4:
                continue
            ymid = (ya + yb) * 0.5
            m_band = "mat_l185_br_blue" if (ymid < 1.72 or ymid > 2.76) else ("mat_l185_coach_white" if ymid < 1.80 else "mat_l185_ic_grey")
            if ymid > 2.86:
                m_band = "mat_l185_train_roof"
            mb.wall_rect_holes("z", zend + nz_sign * 0.035, 0.07, -COACH_HALF_W * 0.94, COACH_HALF_W * 0.94,
                               ya, yb, [(-0.48, 0.48, COACH_FLOOR_Y, 3.24)] if (ymid > COACH_FLOOR_Y and ymid < 3.24) else [],
                               m_band, mat_inner="mat_l185_coach_wall", face_normal_sign=nz_sign)
        # Fill above end wall to roof curve using simple arch-ish trapezoid from y=3.48 up
        # Add gangway door frame trim (interior)
        for sgn_x in (-1.0, 1.0):
            mb.box((sgn_x * 0.50, (COACH_FLOOR_Y + 3.24) * 0.5, zend - nz_sign * 0.02), (0.06, 3.24 - COACH_FLOOR_Y, 0.09), "mat_l185_coach_wood")
        mb.box((0.0, 3.25, zend - nz_sign * 0.02), (1.06, 0.06, 0.09), "mat_l185_coach_wood")

        # Corrugated rubber gangway bellows extending 0.25m outward on each end (half of 0.50m car gap)
        for k in range(4):
            zz = zend + nz_sign * (0.05 + k * 0.062)
            # rectangular ring frame of 4 rubber bars outer width 1.16, height from 1.10 to 3.30
            mb.box((-0.55, 2.20, zz), (0.08, 2.18, 0.045), "mat_l185_rubber")
            mb.box((0.55, 2.20, zz), (0.08, 2.18, 0.045), "mat_l185_rubber")
            mb.box((0.0, 3.29, zz), (1.18, 0.08, 0.045), "mat_l185_rubber")
            mb.box((0.0, 1.11, zz), (1.18, 0.06, 0.045), "mat_l185_rubber")
        # Gangway steel floor bridge plate (half gap 0.25m)
        mb.box((0.0, COACH_FLOOR_Y - 0.015, zend + nz_sign * 0.125), (1.00, 0.03, 0.25), "mat_l185_steel_polished")
        # Underframe coupler box
        mb.box((0.0, 0.84, zend + nz_sign * 0.18), (0.36, 0.24, 0.38), "mat_l185_underframe", bevel=0.02)
        # End buffers
        for sx in (-0.86, 0.86):
            mb.cyl_between((sx, 1.02, zend), (sx, 1.02, zend + nz_sign * 0.26), 0.13, 12, "mat_l185_underframe", cap_mat="mat_l185_steel_polished")

    # Roof shell: loft along Z for upper roof profile arc (points from left y=2.86 over crown 3.78 to right y=2.86)
    roof_prof = coach_cross_section()[6:21]  # from (-1.37,2.86) over crown to (+1.37,2.86)
    # Add inner ceiling cove just below roof for interior (also closes roof underside from inside so opaque!)
    n_roof = len(roof_prof)
    roof_rings = []
    for zz in (z0, z1):
        roof_rings.append([(px, py, zz) for (px, py) in roof_prof])
    # Build roof top surface strips explicitly (open arc -> 20 quads per bay, segment along Z into ~1.9m bays for smooth shading)
    n_z_seg = 12
    for iz in range(n_z_seg):
        za = z0 + (z1 - z0) * (iz / n_z_seg)
        zb = z0 + (z1 - z0) * ((iz + 1) / n_z_seg)
        for ip in range(n_roof - 1):
            pa, pb = roof_prof[ip], roof_prof[ip + 1]
            q = [(pa[0], pa[1], za), (pb[0], pb[1], za), (pb[0], pb[1], zb), (pa[0], pa[1], zb)]
            pm = vscale(vadd(vadd(q[0], q[1]), vadd(q[2], q[3])), 0.25)
            hint = (pm[0], pm[1] - 2.2, 0.0)  # outward from below
            m_r = "mat_l185_br_blue" if (pa[1] < 2.86 or pb[1] < 2.86) else "mat_l185_train_roof"
            if iz == 0 and ip < 2:
                m_r = "mat_l185_br_blue"
            mb.poly(q, [(0, 2), (0.3, 2), (0.3, 0), (0, 0)], m_r, smooth=True, hint=hint)

    # Inner ceiling flat & cove surfaces (facing DOWNWARD into interior)
    ceil_w = 1.66
    ceil_y = COACH_CEIL_Y  # 3.38
    for iz in range(n_z_seg):
        za = z0 + (z1 - z0) * (iz / n_z_seg)
        zb = z0 + (z1 - z0) * ((iz + 1) / n_z_seg)
        # flat ceiling centre
        q = [(-ceil_w * 0.5, ceil_y, za), (ceil_w * 0.5, ceil_y, za), (ceil_w * 0.5, ceil_y, zb), (-ceil_w * 0.5, ceil_y, zb)]
        mb.poly(q, [(0, 0), (ceil_w, 0), (ceil_w, zb - za), (0, zb - za)], "mat_l185_coach_wall", smooth=False, hint=(0, -1, 0))
        # side coves from x=+-0.83 y=3.38 down to x=+-1.27 y=3.06 (meeting side wall top slice)
        for sgn in (-1.0, 1.0):
            qa = (sgn * ceil_w * 0.5, ceil_y, za)
            qb = (sgn * COACH_INNER_HALF_W, 3.06, za)
            qc = (sgn * COACH_INNER_HALF_W, 3.06, zb)
            qd = (sgn * ceil_w * 0.5, ceil_y, zb)
            mb.poly([qa, qb, qc, qd], [(0, 0), (0.5, 0), (0.5, zb - za), (0, zb - za)], "mat_l185_coach_wall", smooth=True, hint=(-sgn * 0.4, -1.0, 0))

    # Carriage ceiling light diffuser runs along ceiling
    for lx in (-0.32, 0.32):
        mb.box((lx, ceil_y - 0.02, 0.0), (0.14, 0.03, L - 1.6), "mat_l185_carriage_lamp")

    # Roof air-conditioning pods / ventilator domes on exterior roof
    if hst_style:
        for z_pod in (-6.5, -2.2, 2.2, 6.5):
            mb.box((0.0, 3.80, z_pod), (1.45, 0.10, 1.65), "mat_l185_train_roof", bevel=0.04)
    else:
        for z_v in (-8.0, -4.0, 0.0, 4.0, 8.0):
            mb.cyl_between((0.0, 3.76, z_v), (0.0, 3.86, z_v), 0.11, 10, "mat_l185_train_roof")

    # Underframe chassis & equipment
    build_coach_underframe(mb, L)

    # Floor slab (lino top, dark edge)
    mb.box((0.0, COACH_FLOOR_Y - 0.04, 0.0), (2.64, 0.08, L - 0.10), "mat_l185_underframe",
           face_mats={"+Y": "mat_l185_lino"})

    # Door leaves (open position for enterable coaches, closed position for exterior coaches) & grab poles
    for dz in COACH_DOOR_Z:
        for sgn in (-1.0, 1.0):
            if enterable:
                # Sliding door slid INWARD along exterior side onto solid pier between doorway (8.425..9.85 zone):
                # centre at dz - sign(dz)*1.26 -> leaf spans ~[8.62, 9.66], fully on solid pier, clear of window & ramp.
                slide_z = dz - (1.26 if dz > 0 else -1.26)
                lx = sgn * (COACH_HALF_W + 0.025)
                # Door leaf with lower blue & upper grey panels + window glass
                mb.box((lx, 2.12, slide_z), (0.035, 1.94, 1.04), "mat_l185_ic_grey", bevel=0.006, seg=1,
                       face_mats={"+X" if sgn > 0 else "-X": "mat_l185_br_blue" if False else "mat_l185_ic_grey"})
                # Blue lower band overlay on door leaf
                mb.box((lx + sgn * 0.019, 1.47, slide_z), (0.008, 0.62, 1.02), "mat_l185_br_blue")
                # Small door window glass
                mb.box((lx + sgn * 0.021, 2.36, slide_z), (0.006, 0.56, 0.62), "mat_l185_window_glass")
                # Door frame trim around opening
                for ez in (dz - COACH_DOOR_W * 0.5 - 0.03, dz + COACH_DOOR_W * 0.5 + 0.03):
                    mb.box((sgn * (COACH_HALF_W - 0.04), 2.12, ez), (0.09, 1.98, 0.05), "mat_l185_aluminum")
                mb.box((sgn * (COACH_HALF_W - 0.04), COACH_DOOR_HEAD_Y + 0.02, dz), (0.09, 0.05, 1.20), "mat_l185_aluminum")
                # Grab pole inside vestibule beside doorway (offset clear of passage)
                gz = dz + (0.68 if dz > 0 else -0.68)
                mb.cyl_between((sgn * 1.08, COACH_FLOOR_Y, gz), (sgn * 1.08, 3.05, gz), 0.021, 10, "mat_l185_aluminum")

                # Threshold ramp plate bridging gap from platform (x=+-1.80, y_local=0.915) up to floor (x=+-1.05, y_local=1.14)
                run = 1.80 - 1.26
                rise = COACH_FLOOR_Y - 0.915
                slope = math.atan2(rise, run) * (1.0 if sgn > 0 else -1.0)  # sign check below
                # For sgn=+1 moving +X from inner (1.05,1.14) to outer (1.80,0.915) decreases y -> dy/dx = -rise/run
                ang = -math.atan2(rise, run) if sgn > 0 else math.atan2(rise, run)
                cx = sgn * (1.80 + 1.26) * 0.5
                cy = (0.915 + COACH_FLOOR_Y) * 0.5 - 0.012
                length_r = math.sqrt(run * run + rise * rise) + 0.02
                mb.wedge_box((cx, cy, dz), (length_r, 0.02, 1.04), ang, "mat_l185_aluminum")
            else:
                # Closed double-leaf plug doors flush in door outline
                lx = sgn * (COACH_HALF_W + 0.004)
                for s2 in (-1.0, 1.0):
                    lz = dz + s2 * 0.27
                    mb.box((lx, 2.10, lz), (0.012, 1.92, 0.52), "mat_l185_br_blue")
                    mb.box((lx + sgn * 0.007, 2.10, lz), (0.006, 1.90, 0.50), "mat_l185_ic_grey")
                    mb.box((lx + sgn * 0.011, 2.32, lz), (0.005, 0.55, 0.32), "mat_l185_window_glass")

    # Coach destination board mounting plate above window band (waist board below windows or between doors)
    # Place small frame on both sides between windows at z=0 (over central window or beside door) -> put at z = 0 above window sill? Use plate at x = +-1.38, y=2.22, z=+9.15 (vestibule end panel between door and window!)
    for sgn in (-1.0, 1.0):
        mb.box((sgn * (COACH_HALF_W + 0.015), 2.24, 9.12), (0.02, 0.34, 1.42), "mat_l185_board_casing")
        # face quad with mat_l185_splitflap_pos? No, use dedicated placeholder material overridden in prefab by name "mat_l185_cdest_0"
        xq = sgn * (COACH_HALF_W + 0.027)
        if sgn > 0:
            q = [(xq, 2.24 - 0.15, 9.12 - 0.68), (xq, 2.24 - 0.15, 9.12 + 0.68), (xq, 2.24 + 0.15, 9.12 + 0.68), (xq, 2.24 + 0.15, 9.12 - 0.68)]
        else:
            q = [(xq, 2.24 - 0.15, 9.12 + 0.68), (xq, 2.24 - 0.15, 9.12 - 0.68), (xq, 2.24 + 0.15, 9.12 - 0.68), (xq, 2.24 + 0.15, 9.12 + 0.68)]
        mb.poly(q, [(0, 1), (1, 1), (1, 0), (0, 0)], "mat_l185_cdest_0", smooth=False, hint=(sgn, 0, 0))

    # Interior furniture & collider boxes for enterable coaches
    furniture_colliders = []
    if enterable and seats_and_furn:
        # Bench section helper along Z from za..zb on side sgn (+1 right wall, -1 left wall)
        def bench_run(sgn, za, zb):
            length_b = zb - za
            zmid = (za + zb) * 0.5
            # seat cushion box: x from inner_wall 1.27 inward by 0.50 -> centre x = sgn*(1.27 - 0.25) = +-1.02, y 1.14..1.56
            mb.box((sgn * 1.02, 1.35, zmid), (0.50, 0.42, length_b), "mat_l185_moquette", bevel=0.02, seg=1)
            # seat backrest against wall x +-1.22, y 1.56..2.08
            mb.box((sgn * 1.22, 1.82, zmid), (0.10, 0.52, length_b), "mat_l185_moquette", bevel=0.02, seg=1)
            # seat end modesty panels in cream laminate at ends & every 1.8m divider strip
            n_div = max(1, int(length_b / 1.85))
            for k in range(n_div + 1):
                zd = za + (zb - za) * (k / n_div)
                zd_clamped = min(max(zd, za + 0.02), zb - 0.02)
                mb.box((sgn * 1.02, 1.40, zd_clamped), (0.48, 0.52, 0.035), "mat_l185_coach_wall", bevel=0.008, seg=1)
            # Support legs / modesty front board under seat
            mb.box((sgn * 0.83, 1.24, zmid), (0.05, 0.20, length_b - 0.04), "mat_l185_coach_wall")
            # Collider covers seat footprint & backrest (height up to 2.10) so player stops at seat front x=+-0.77
            furniture_colliders.append({
                "center": [sgn * 1.03, (COACH_FLOOR_Y + 2.10) * 0.5, zmid],
                "size": [0.52, 2.10 - COACH_FLOOR_Y, length_b],
            })

        # Right side (+X): benches from -6.2 to +9.2 (leave luggage zone -9.2..-6.2)
        bench_run(1.0, -6.2, 9.2)
        # Left side (-X): benches -6.2..2.1 and 4.9..9.2, table bay 2.1..4.9
        bench_run(-1.0, -6.2, 2.1)
        bench_run(-1.0, 4.9, 9.2)

        # 4-person table bay on left side z in [2.1, 4.9]
        # Two facing bench seats at z in [2.15, 2.77] and [4.23, 4.85], depth x from 0.77..1.27
        for zc_b in (2.46, 4.54):
            mb.box((-1.02, 1.35, zc_b), (0.50, 0.42, 0.62), "mat_l185_moquette", bevel=0.02, seg=1)
            # low backrest on outer side of each facing bench
            s_back = -1.0 if zc_b < 3.5 else 1.0
            mb.box((-1.02, 1.80, zc_b + s_back * 0.27), (0.50, 0.50, 0.08), "mat_l185_moquette", bevel=0.02, seg=1)
        # Teak table top (y = 1.90 top -> floor 1.14 + 0.76 = 1.90) & pedestal leg
        mb.box((-0.88, 1.88, 3.50), (0.78, 0.04, 1.15), "mat_l185_coach_wood", bevel=0.012, seg=1)
        mb.box((-0.92, 1.50, 3.50), (0.08, 0.72, 0.08), "mat_l185_aluminum")
        # Table bay collider covers furniture depth to x=-0.49 (walkway from -0.49 to +0.77 = 1.26m wide!)
        furniture_colliders.append({
            "center": [-0.89, (COACH_FLOOR_Y + 2.06) * 0.5, 3.50],
            "size": [0.80, 2.06 - COACH_FLOOR_Y, 2.80],
        })

        # Overhead luggage racks above windows (above head height, no collider) z in [-6.2, 9.2] along both walls
        for sgn in (-1.0, 1.0):
            x_wall = sgn * 1.24
            x_in = sgn * 0.83
            y_r = 3.05
            # two long rail tubes
            mb.tube_path([(x_wall, y_r + 0.03, -6.2), (x_wall, y_r + 0.03, 9.2)], 0.018, 8, "mat_l185_aluminum")
            mb.tube_path([(x_in, y_r, -6.2), (x_in, y_r, 9.2)], 0.020, 8, "mat_l185_aluminum")
            mb.tube_path([(x_in, y_r + 0.10, -6.2), (x_in, y_r + 0.10, 9.2)], 0.012, 6, "mat_l185_aluminum")
            # Cross slats every 0.16m (open luggage rack bars!)
            z_s = -6.15
            while z_s < 9.15:
                mb.cyl_between((x_wall, y_r + 0.01, z_s), (x_in, y_r - 0.01, z_s), 0.009, 5, "mat_l185_aluminum")
                z_s += 0.18
            # Wall support brackets every 1.8m
            z_b = -5.8
            while z_b < 9.1:
                mb.cyl_between((x_wall, y_r + 0.26, z_b), (x_in + sgn * 0.02, y_r, z_b), 0.013, 6, "mat_l185_aluminum")
                z_b += 1.8

        # Luggage / bike storage zone z in [-9.2, -6.4]
        # Left wall luggage shelf rails (2 tiers) & low luggage compartment rail
        mb.box((-1.02, 1.30, -7.8), (0.48, 0.04, 2.5), "mat_l185_aluminum")
        mb.box((-1.02, 2.10, -7.8), (0.48, 0.04, 2.5), "mat_l185_aluminum")
        for zz in (-9.0, -7.8, -6.6):
            mb.cyl_between((-1.24, COACH_FLOOR_Y, zz), (-1.24, 2.55, zz), 0.02, 8, "mat_l185_aluminum")
            mb.cyl_between((-1.24, 2.10, zz), (-0.82, 2.10, zz), 0.016, 6, "mat_l185_aluminum")
        furniture_colliders.append({"center": [-1.04, 1.65, -7.8], "size": [0.48, 1.02, 2.6]})
        # Vintage suitcases on shelf & floor
        mb.box((-1.03, 2.28, -8.3), (0.34, 0.32, 0.62), "mat_l185_leather", bevel=0.04, seg=2)
        mb.box((-1.03, 2.28, -7.6), (0.34, 0.32, 0.54), "mat_l185_leather", bevel=0.04, seg=2)
        mb.box((-1.02, 1.56, -8.0), (0.40, 0.48, 0.72), "mat_l185_leather", bevel=0.045, seg=2)
        # Brass suitcase latches
        for zz in (-8.12, -7.88):
            mb.box((-0.81, 1.62, zz), (0.015, 0.05, 0.04), "mat_l185_brass")
        # Bike storage U-hoops on right side of storage bay (near wall, compact footprint)
        for zz in (-8.6, -7.6, -6.8):
            hoop = [(1.22, COACH_FLOOR_Y, zz), (1.05, COACH_FLOOR_Y + 0.35, zz), (1.05, COACH_FLOOR_Y + 0.72, zz), (1.20, COACH_FLOOR_Y + 0.85, zz)]
            mb.tube_path(hoop, 0.016, 8, "mat_l185_aluminum")

    # Add interior door threshold bridge colliders & wall colliders separately in manifest (Godot builder).
    return furniture_colliders


def build_coach(name: str, L: float, hst_style: bool, enterable: bool, mats, col, zoo):
    mb = Builder(name, mats)
    furn_col = build_coach_body_exterior(mb, L, hst_style, enterable=enterable, seats_and_furn=enterable)
    obj = mb.finish(col, mats, zoo)
    # Store furniture collider metadata in a custom Python-side dict for manifest
    MANIFEST_COLLIDERS[name] = furn_col
    return obj


MANIFEST_COLLIDERS = {}



# ---- Exact plane-parametric nose helpers (zero buried windows / fan artifacts) ----

def plane_quad_normal(q):
    # q = [BL, BR, TR, TL] -> outward normal (up & forward +Z for front faces)
    n = vnorm(vcross(vsub(q[1], q[0]), vsub(q[3], q[0])))
    if n[2] < 0.0:
        n = vscale(n, -1.0)
    return n


def bilerp_pt(q, u, v):
    b0 = vlerp(q[0], q[1], u)
    b1 = vlerp(q[3], q[2], u)
    return vlerp(b0, b1, v)


def bilerp_patch(mb: Builder, q, u0: float, v0: float, u1: float, v1: float, offset_n: float,
                 mat: str, n_out=None, uvs=None):
    n = n_out if n_out is not None else plane_quad_normal(q)
    pts = [
        vadd(bilerp_pt(q, u0, v0), vscale(n, offset_n)),
        vadd(bilerp_pt(q, u1, v0), vscale(n, offset_n)),
        vadd(bilerp_pt(q, u1, v1), vscale(n, offset_n)),
        vadd(bilerp_pt(q, u0, v1), vscale(n, offset_n)),
    ]
    if uvs is None:
        uvs = [(0, 1), (1, 1), (1, 0), (0, 0)]
    mb.poly(pts, uvs, mat, smooth=False, hint=n)


def flush_box(mb: Builder, q, u0: float, v0: float, u1: float, v1: float,
              off_base: float, depth: float, mat: str, top_mat: str | None = None):
    n = plane_quad_normal(q)
    # In-plane tangent axes for side face hints
    u_dir = vnorm(vsub(q[1], q[0]))
    v_dir = vnorm(vsub(q[3], q[0]))
    b = [
        vadd(bilerp_pt(q, u0, v0), vscale(n, off_base)),
        vadd(bilerp_pt(q, u1, v0), vscale(n, off_base)),
        vadd(bilerp_pt(q, u1, v1), vscale(n, off_base)),
        vadd(bilerp_pt(q, u0, v1), vscale(n, off_base)),
    ]
    t = [vadd(p, vscale(n, depth)) for p in b]
    # Top face outward along n
    mb.poly(t, [(0, 1), (1, 1), (1, 0), (0, 0)], top_mat if top_mat else mat, smooth=False, hint=n)
    # 4 side faces with outward hints
    hints = [vscale(v_dir, -1.0), u_dir, v_dir, vscale(u_dir, -1.0)]
    quads = [
        [b[0], b[1], t[1], t[0]],
        [b[1], b[2], t[2], t[1]],
        [b[2], b[3], t[3], t[2]],
        [b[3], b[0], t[0], t[3]],
    ]
    for qp, hh in zip(quads, hints):
        mb.poly(qp, [(0, 1), (1, 1), (1, 0), (0, 0)], mat, smooth=False, hint=hh)


def add_flush_windscreen(mb: Builder, CF, uv_rect, n_front):
    u0, v0, u1, v1 = uv_rect
    # Outer rubber gasket bezel block flush on nose surface
    flush_box(mb, CF, u0 - 0.012, v0 - 0.016, u1 + 0.012, v1 + 0.016, 0.001, 0.010, "mat_l185_rubber")
    # Dark interior backing behind glass (inside bezel footprint, top at +0.012)
    bilerp_patch(mb, CF, u0, v0, u1, v1, 0.0115, "mat_l185_board_back", n_out=n_front)
    # Glossy tinted windshield pane just above backing (+0.014m, above nose plane so never occluded)
    bilerp_patch(mb, CF, u0, v0, u1, v1, 0.014, "mat_l185_window_glass", n_out=n_front)
    # Wiper arms resting on glass (+0.020m)
    w_base = vadd(bilerp_pt(CF, u0 + (u1 - u0) * 0.35, v0 + 0.04), vscale(n_front, 0.020))
    w_tip = vadd(bilerp_pt(CF, u0 + (u1 - u0) * 0.72, v0 + (v1 - v0) * 0.62), vscale(n_front, 0.020))
    mb.tube_path([w_base, w_tip], 0.013, 5, "mat_l185_roof_iron", cap_ends=True)
    # Centre blade spine
    w_tip2 = vadd(bilerp_pt(CF, u0 + (u1 - u0) * 0.62, v0 + (v1 - v0) * 0.78), vscale(n_front, 0.021))
    mb.tube_path([w_base, w_tip2], 0.010, 5, "mat_l185_rubber", cap_ends=False)


def build_round_lamp(mb: Builder, pos_plane, n_front, radius: float, lens_mat: str):
    base = vadd(pos_plane, vscale(n_front, 0.004))
    mid = vadd(pos_plane, vscale(n_front, 0.022))
    top = vadd(pos_plane, vscale(n_front, 0.032))
    mb.cyl_between(base, mid, radius * 1.18, 14, "mat_l185_steel_polished", cap_mat="mat_l185_steel_polished")
    mb.cyl_between(mid, top, radius, 14, lens_mat, cap_mat=lens_mat)


def _cab_ring_25(z_of_y, half_w: float, y_bot: float, y_top: float) -> list:
    norm = [
        (-0.86, 0.00), (-0.97, 0.04), (-1.0, 0.12), (-1.0, 0.25), (-1.0, 0.40), (-1.0, 0.55),
        (-0.99, 0.68), (-0.95, 0.78), (-0.88, 0.86), (-0.76, 0.92), (-0.58, 0.965), (-0.32, 0.992),
        (0.0, 1.0),
        (0.32, 0.992), (0.58, 0.965), (0.76, 0.92), (0.88, 0.86), (0.95, 0.78), (0.99, 0.68),
        (1.0, 0.55), (1.0, 0.40), (1.0, 0.25), (1.0, 0.12), (0.97, 0.04), (0.86, 0.00),
    ]
    ring = []
    for (nx, ny) in norm:
        y = y_bot + ny * (y_top - y_bot)
        ring.append((nx * half_w, y, z_of_y(y)))
    return ring


def _loft_ring_series(mb: Builder, rings: list, mat_fn):
    n_p = len(rings[0])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        c_axis = (0.0, 2.2, (r0[0][2] + r1[0][2]) * 0.5)
        for j in range(n_p):
            nj = (j + 1) % n_p
            p0, p1 = r0[j], r0[nj]
            p2, p3 = r1[nj], r1[j]
            avg_y = (p0[1] + p1[1] + p2[1] + p3[1]) * 0.25
            pm = vscale(vadd(vadd(p0, p1), vadd(p2, p3)), 0.25)
            hint = (pm[0], pm[1] - 2.1, 0.0)
            if vlen(hint) < 1e-4:
                hint = (0, 1, 0)
            m_c = mat_fn(i, j, avg_y, pm)
            w_u = vlen(vsub(p1, p0))
            h_v = vlen(vsub(p3, p0))
            mb.poly([p0, p1, p2, p3], [(0, h_v), (w_u, h_v), (w_u, 0), (0, 0)], m_c, smooth=True, hint=hint)


def _flat_ring_fan(mb: Builder, ring: list, mat: str, normal_hint):
    cx = sum(p[0] for p in ring) / len(ring)
    cy = sum(p[1] for p in ring) / len(ring)
    cz = sum(p[2] for p in ring) / len(ring)
    c = (cx, cy, cz)
    for j in range(len(ring)):
        nj = (j + 1) % len(ring)
        mb.poly([c, ring[j], ring[nj]], [(0.5, 0.5), (0.2, 0.2), (0.8, 0.2)], mat, smooth=False, hint=normal_hint)


def _build_loco_rear(mb: Builder, z_rear: float, hw: float, y_top: float, loco_mat: str):
    # Rear bulkhead fan in body blue at exact z_rear facing -Z
    ring = _cab_ring_25(lambda y: z_rear, hw, 1.06, y_top)
    _flat_ring_fan(mb, ring, loco_mat, (0, 0, -1))
    # Corridor gangway door & rubber surround facing -Z
    mb.box((0.0, 2.15, z_rear - 0.05), (1.05, 2.10, 0.06), "mat_l185_rubber")
    mb.box((0.0, 2.15, z_rear - 0.085), (0.84, 1.94, 0.03), "mat_l185_ic_grey")
    mb.box((0.0, 2.42, z_rear - 0.105), (0.50, 0.55, 0.012), "mat_l185_window_glass")
    # Rear red marker lamps & buffers & red beam
    mb.box((0.0, 1.04, z_rear - 0.07), (2.42, 0.26, 0.14), "mat_l185_buffer_red", bevel=0.015)
    for sx in (-0.86, 0.86):
        mb.cyl_between((sx, 1.0, z_rear - 0.05), (sx, 1.0, z_rear - 0.28), 0.15, 14, "mat_l185_underframe", cap_mat="mat_l185_steel_polished")
        mb.cyl_between((sx * 0.9, 1.85, z_rear - 0.02), (sx * 0.9, 1.85, z_rear - 0.06), 0.045, 10, "mat_l185_tail_lamp")


def build_hst_body(mats, col, zoo):
    """Class 43 HST power car: sculpted raked planar cab nose with flush twin windscreens."""
    mb = Builder("l185_hst_power_body", mats)
    z_rear = -HST_L * 0.5

    # Main body rings (vertical cross-sections) from rear to cab base z = 7.0, then nose rings to raked front plane
    # Nose plane: z = 8.94 - 0.36*(y - 1.06)
    def z_nose_of_y(y):
        return 8.94 - 0.36 * (y - 1.06)

    r_body0 = _cab_ring_25(lambda y: z_rear, 1.37, 1.06, 3.88)
    r_body1 = _cab_ring_25(lambda y: -3.0, 1.37, 1.06, 3.88)
    r_body2 = _cab_ring_25(lambda y: 6.6, 1.37, 1.06, 3.88)
    r_mid = _cab_ring_25(lambda y: 8.94 - 0.36 * (y - 1.06) * 0.35, 1.33, 1.06, 3.52)
    r_nose = _cab_ring_25(z_nose_of_y, 1.27, 1.06, 3.16)
    rings = [r_body0, r_body1, r_body2, r_mid, r_nose]

    def mat_fn(i, j, avg_y, pm):
        zmid = pm[2]
        # Yellow wraps around nose last segment & front portion of mid segment
        if i == 3 and avg_y > 1.08 and avg_y < 3.08:
            return "mat_l185_train_yellow"
        if avg_y > 3.16:
            return "mat_l185_train_roof"
        if avg_y < 1.72:
            return "mat_l185_br_blue"
        if avg_y < 1.80:
            return "mat_l185_coach_white"
        if avg_y < 2.76:
            return "mat_l185_ic_grey"
        if avg_y < 2.92:
            return "mat_l185_br_blue"
        return "mat_l185_train_roof"

    _loft_ring_series(mb, rings, mat_fn)

    # Planar yellow front cap on exact nose plane (uniform yellow, zero red fan)
    n_front = plane_quad_normal([
        (-1.2, 1.2, z_nose_of_y(1.2)), (1.2, 1.2, z_nose_of_y(1.2)),
        (1.2, 3.0, z_nose_of_y(3.0)), (-1.2, 3.0, z_nose_of_y(3.0)),
    ])
    _flat_ring_fan(mb, r_nose, "mat_l185_train_yellow", n_front)

    # CF reference quad on exact nose plane
    CF = [
        (-1.24, 1.16, z_nose_of_y(1.16)), (1.24, 1.16, z_nose_of_y(1.16)),
        (1.20, 3.08, z_nose_of_y(3.08)), (-1.20, 3.08, z_nose_of_y(3.08)),
    ]
    n_cf = plane_quad_normal(CF)
    # Cab interior blockout well behind front plane
    mb.box((0.0, 2.0, 6.2), (2.05, 1.7, 1.6), "mat_l185_board_back")

    # Twin raked windscreens
    add_flush_windscreen(mb, CF, (0.055, 0.34, 0.465, 0.87), n_cf)
    add_flush_windscreen(mb, CF, (0.535, 0.34, 0.945, 0.87), n_cf)

    # Lower coupling hatch panel (flush dark box on yellow nose)
    flush_box(mb, CF, 0.42, 0.06, 0.58, 0.28, 0.002, 0.014, "mat_l185_board_casing")
    bilerp_patch(mb, CF, 0.435, 0.08, 0.565, 0.26, 0.018, "mat_l185_underframe", n_out=n_cf)

    # Headlights & red marker lamps on yellow nose
    for uc in (0.145, 0.855):
        p_lens = bilerp_pt(CF, uc, 0.20)
        build_round_lamp(mb, p_lens, n_cf, 0.058, "mat_l185_lamp_lens")
        p_mark = bilerp_pt(CF, uc, 0.285)
        build_round_lamp(mb, p_mark, n_cf, 0.028, "mat_l185_tail_lamp")

    # Straight red buffer beam across bottom of nose & buffers
    flush_box(mb, CF, -0.03, -0.06, 1.03, 0.025, 0.004, 0.045, "mat_l185_buffer_red")
    for uc in (0.20, 0.80):
        pb = bilerp_pt(CF, uc, -0.04)
        mb.cyl_between(pb, vadd(pb, vscale(n_cf, 0.26)), 0.15, 14, "mat_l185_underframe", cap_mat="mat_l185_steel_polished")

    # Side cab door & side window on blue/grey body, louvre grilles, roof exhaust hatch
    for sgn in (-1.0, 1.0):
        for zg, glen in ((-3.6, 3.8), (1.2, 3.0)):
            mb.box((sgn * 1.374, 2.22, zg), (0.018, 0.95, glen), "mat_l185_board_back")
            for k in range(11):
                yy = 1.80 + k * 0.082
                mb.box((sgn * 1.384, yy, zg), (0.012, 0.024, glen - 0.08), "mat_l185_roof_iron")
        # Cab side door & window (flat body side x = +-1.37)
        mb.box((sgn * 1.375, 2.05, 5.45), (0.012, 1.82, 0.86), "mat_l185_ic_grey")
        mb.box((sgn * 1.384, 2.40, 5.45), (0.008, 0.56, 0.62), "mat_l185_window_glass")
        mb.box((sgn * 1.388, 1.86, 5.76), (0.014, 0.03, 0.14), "mat_l185_steel_polished")

    # Roof exhaust hatch on cab roof
    mb.box((0.0, 3.86, 3.4), (1.10, 0.05, 1.30), "mat_l185_board_back")
    for k in range(9):
        mb.box((0.0, 3.89, 2.85 + k * 0.13), (1.00, 0.014, 0.04), "mat_l185_roof_iron")

    # Rear & underframe
    _build_loco_rear(mb, z_rear, 1.37, 3.88, "mat_l185_br_blue")
    mb.box((0.0, 0.96, 0.0), (2.50, 0.20, HST_L - 0.3), "mat_l185_underframe")
    for zc, ln in ((-2.6, 2.8), (0.8, 2.4)):
        mb.box((0.0, 0.70, zc), (1.95, 0.46, ln), "mat_l185_underframe", bevel=0.04)

    return mb.finish(col, mats, zoo)


def build_deltic_body(mats, col, zoo):
    """BR Class 55 Deltic '55018': yellow planar nose with big twin windscreens & headcode box, blue body, Co-Co."""
    mb = Builder("l185_deltic_body", mats)
    z_rear = -DELTIC_L * 0.5

    # Nose plane: z = 10.50 - 0.08*(y - 1.06)
    def z_nose_of_y(y):
        return 10.50 - 0.08 * (y - 1.06)

    r_body0 = _cab_ring_25(lambda y: z_rear, 1.37, 1.06, 3.90)
    r_body1 = _cab_ring_25(lambda y: -2.0, 1.37, 1.06, 3.90)
    r_body2 = _cab_ring_25(lambda y: 9.7, 1.37, 1.06, 3.90)
    r_mid = _cab_ring_25(lambda y: 10.50 - 0.08 * (y - 1.06) * 0.45, 1.365, 1.06, 3.78)
    r_nose = _cab_ring_25(z_nose_of_y, 1.345, 1.06, 3.68)
    rings = [r_body0, r_body1, r_body2, r_mid, r_nose]

    def mat_fn(i, j, avg_y, pm):
        if i == 3 and avg_y > 1.08:
            return "mat_l185_train_yellow"
        if avg_y > 3.50:
            return "mat_l185_train_roof"
        return "mat_l185_br_blue"

    _loft_ring_series(mb, rings, mat_fn)
    n_front = plane_quad_normal([
        (-1.2, 1.2, z_nose_of_y(1.2)), (1.2, 1.2, z_nose_of_y(1.2)),
        (1.2, 3.0, z_nose_of_y(3.0)), (-1.2, 3.0, z_nose_of_y(3.0)),
    ])
    _flat_ring_fan(mb, r_nose, "mat_l185_train_yellow", n_front)

    CF = [
        (-1.28, 1.14, z_nose_of_y(1.14)), (1.28, 1.14, z_nose_of_y(1.14)),
        (1.24, 3.54, z_nose_of_y(3.54)), (-1.24, 3.54, z_nose_of_y(3.54)),
    ]
    n_cf = plane_quad_normal(CF)
    mb.box((0.0, 2.2, 8.8), (2.1, 1.8, 1.4), "mat_l185_board_back")

    # Big twin windscreens with yellow centre pillar
    add_flush_windscreen(mb, CF, (0.045, 0.42, 0.47, 0.86), n_cf)
    add_flush_windscreen(mb, CF, (0.53, 0.42, 0.955, 0.86), n_cf)

    # Deltic headcode box mounted on yellow brow above windscreens (extrapolated onto same plane)
    flush_box(mb, CF, 0.37, 0.89, 0.63, 1.035, 0.002, 0.075, "mat_l185_train_yellow")
    bilerp_patch(mb, CF, 0.385, 0.905, 0.615, 1.02, 0.078, "mat_l185_board_back", n_out=n_cf)

    # Nose access door seam outline on yellow nose below centre pillar
    seam_uv = [(0.43, 0.05), (0.57, 0.05), (0.57, 0.38), (0.43, 0.38)]
    for k in range(4):
        pa = vadd(bilerp_pt(CF, *seam_uv[k]), vscale(n_cf, 0.004))
        pb = vadd(bilerp_pt(CF, *seam_uv[(k + 1) % 4]), vscale(n_cf, 0.004))
        mb.tube_path([pa, pb], 0.008, 4, "mat_l185_rail_rust", cap_ends=False)
    # Small chrome door handle on nose door
    hp = bilerp_pt(CF, 0.545, 0.24)
    flush_box(mb, CF, 0.53, 0.22, 0.56, 0.26, 0.002, 0.016, "mat_l185_steel_polished")

    # Twin round headlights below windscreens & small red markers above
    for uc in (0.25, 0.75):
        build_round_lamp(mb, bilerp_pt(CF, uc, 0.26), n_cf, 0.072, "mat_l185_lamp_lens")
        build_round_lamp(mb, bilerp_pt(CF, uc, 0.34), n_cf, 0.032, "mat_l185_tail_lamp")

    # Red buffer beam & twin large buffers
    flush_box(mb, CF, -0.02, -0.055, 1.02, 0.025, 0.004, 0.05, "mat_l185_buffer_red")
    for uc in (0.19, 0.81):
        pb = bilerp_pt(CF, uc, -0.045)
        mb.cyl_between(pb, vadd(pb, vscale(n_cf, 0.28)), 0.16, 14, "mat_l185_underframe", cap_mat="mat_l185_steel_polished")

    # Iconic Deltic side louvre grilles (3 banks per side) & cab doors/windows & number plates
    for sgn in (-1.0, 1.0):
        for zg, glen in ((-4.4, 3.6), (0.0, 3.6), (4.2, 2.4)):
            mb.box((sgn * 1.374, 2.30, zg), (0.018, 1.15, glen), "mat_l185_board_back")
            for k in range(13):
                yy = 1.78 + k * 0.084
                mb.box((sgn * 1.384, yy, zg), (0.012, 0.026, glen - 0.08), "mat_l185_roof_iron")
        for zd in (-8.5, 8.4):
            mb.box((sgn * 1.374, 2.10, zd), (0.012, 1.95, 0.82), "mat_l185_br_blue")
            mb.box((sgn * 1.383, 2.66, zd), (0.008, 0.52, 0.58), "mat_l185_window_glass")
            mb.box((sgn * 1.388, 1.90, zd + 0.28), (0.014, 0.03, 0.13), "mat_l185_steel_polished")
        for znp in (-1.8, 1.8):
            mb.box((sgn * 1.382, 2.28, znp), (0.014, 0.18, 0.58), "mat_l185_board_casing")

    # Roof twin radiator fan grilles
    for zf in (-2.2, 1.2):
        mb.box((0.0, 3.895, zf), (1.72, 0.03, 2.35), "mat_l185_board_back")
        for k in range(18):
            zz = zf - 1.05 + k * 0.124
            mb.box((0.0, 3.915, zz), (1.62, 0.012, 0.045), "mat_l185_roof_iron")

    _build_loco_rear(mb, z_rear, 1.37, 3.90, "mat_l185_br_blue")
    mb.box((0.0, 0.96, 0.0), (2.56, 0.22, DELTIC_L - 0.2), "mat_l185_underframe")
    mb.box((0.0, 0.66, 0.0), (1.85, 0.62, 4.6), "mat_l185_underframe", bevel=0.06)
    for zc in (-4.2, 4.2):
        mb.box((0.0, 0.72, zc), (2.1, 0.44, 1.4), "mat_l185_underframe", bevel=0.03)

    return mb.finish(col, mats, zoo)


# ============================================================================
# Main build & export
# ============================================================================

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    export_col = bpy.data.collections.new("ExportKit")
    scene.collection.children.link(export_col)

    mats = create_preview_materials()

    # Add cdest placeholder material slot name to SLOT list dynamically
    cdest_m = bpy.data.materials.new(name="mat_l185_cdest_0")
    mats["mat_l185_cdest_0"] = cdest_m

    # Roof iron & skins (all vault-local pivot X=0, springing Y=0 -> place at (xc, Y_SPRING, 0))
    build_arch_rib("l185_arch_rib_primary", True, mats, export_col, (-80, 0, 0))
    build_arch_rib("l185_arch_rib_secondary", False, mats, export_col, (-40, 0, 0))
    build_roof_glass_skin(mats, export_col, (0, 0, 0))
    build_roof_slate_skin(mats, export_col, (40, 0, 0))
    build_roof_glazing_bars(mats, export_col, (80, 0, 0))

    # Walls
    build_outer_wall_bay(mats, export_col, (-80, -20, 0))
    build_arcade_bay("open", mats, export_col, (-50, -20, 0))
    build_arcade_bay("bricked", mats, export_col, (-30, -20, 0))
    build_arcade_bay("door", mats, export_col, (-10, -20, 0))
    build_terminus_screen(mats, export_col, (0, 0, -60))
    build_north_screen(mats, export_col, (80, 0, -60))

    # Platform / track / furniture
    build_platform_strip(mats, export_col, (-80, -40, 0))
    build_track_corridor(mats, export_col, (-60, -40, 0))
    build_buffer_stop(mats, export_col, (-40, -40, 0))
    build_platform_bench(mats, export_col, (-25, -40, 0))
    build_railing(mats, export_col, (-15, -40, 0))
    build_splitflap_board("l185_splitflap_board_pos", "mat_l185_splitflap_pos", mats, export_col, (0, -40, 0))
    build_splitflap_board("l185_splitflap_board_neg", "mat_l185_splitflap_neg", mats, export_col, (0, -44, 0))
    build_platform_sign(mats, export_col, (10, -40, 0))
    build_wall_sign(mats, export_col, (15, -40, 0))
    build_station_clock(mats, export_col, (20, -40, 0))

    # Bogies & trains
    build_bogie("l185_bogie_2axle", False, mats, export_col, (30, -40, 0))
    build_bogie("l185_bogie_3axle", True, mats, export_col, (38, -40, 0))
    build_coach("l185_mk3_coach_full", COACH_L, True, True, mats, export_col, (60, -40, 0))
    build_coach("l185_mk3_coach_ext", COACH_L, True, False, mats, export_col, (100, -40, 0))
    build_coach("l185_mk1_coach_full", COACH_L, False, True, mats, export_col, (140, -40, 0))
    build_coach("l185_mk1_coach_ext", COACH_L, False, False, mats, export_col, (180, -40, 0))
    build_hst_body(mats, export_col, (220, -40, 0))
    build_deltic_body(mats, export_col, (260, -40, 0))

    # Write manifest for Godot prefab & scene assembly
    manifest = {
        "vault_centers_x": VAULT_CENTERS_X,
        "y_spring": Y_SPRING,
        "r_span": R_SPAN,
        "track_centers_x": TRACK_CENTERS_X,
        "platforms": PLATFORMS,
        "platform_len": PLATFORM_LEN,
        "z_track_south": Z_TRACK_SOUTH,
        "z_roof_south": Z_SCREEN_SOUTH,
        "z_north": Z_NORTH,
        "z_screen_south": Z_SCREEN_SOUTH,
        "z_arcade_end": Z_ARCADE_END,
        "arcade_modules": ARCADE_MODULES,
        "arcade_open_arch_z": [m["z"] for m in ARCADE_MODULES if m["kind"] == "open"],
        "arcade_closed_arch_z": [m for m in ARCADE_MODULES if m["kind"] != "open"],
        "coach": {
            "L": COACH_L,
            "half_w": COACH_HALF_W,
            "inner_half_w": COACH_INNER_HALF_W,
            "floor_y_local": COACH_FLOOR_Y,
            "ceil_y_local": COACH_CEIL_Y,
            "door_z_local": COACH_DOOR_Z,
            "door_w": COACH_DOOR_W,
            "door_head_y_local": COACH_DOOR_HEAD_Y,
            "bogie_z_local": COACH_BOGIE_Z,
            "bogie_scene": "mod_l185_bogie_2axle",
            "pitch": COACH_PITCH,
            "rail_top_world_y": -0.915,
            "platform_local_y_in_train": 0.915,
            "platform_face_dist_from_track": 1.80,
            "furniture_colliders": MANIFEST_COLLIDERS.get("l185_mk3_coach_full", []),
        },
        "hst": {
            "L": HST_L,
            "bogie_z_local": HST_BOGIE_Z,
            "bogie_scene": "mod_l185_bogie_2axle",
            "roof_world_y": -0.915 + 3.96,
        },
        "deltic": {
            "L": DELTIC_L,
            "bogie_z_local": DELTIC_BOGIE_Z,
            "bogie_scene": "mod_l185_bogie_3axle",
            "roof_world_y": -0.915 + 3.92,
        },
    }
    with open(MANIFEST_OUT, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    os.makedirs(os.path.dirname(BLEND_OUT), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("Saved Level 185 Blender source kit:", BLEND_OUT)

    # Clean selection before export
    bpy.ops.object.select_all(action="DESELECT")
    export_kit_to_glb(GLB_OUT_DIR)
    print("Level 185 Blender build finished with", len(export_col.objects), "exported GLBs.")


if __name__ == "__main__":
    main()
