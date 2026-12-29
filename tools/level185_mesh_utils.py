"""
Geometry construction helpers for Blender 5.3 (Level 185 kit).
All public inputs use Godot coordinates: +X right, +Y up, +Z south/toward viewer.
Converts to Blender via (x, -z, y) (determinant +1, matching L0 pipeline and glTF +Y export).

UV convention on input: Godot/glTF UV (u, v) with v=0 at TOP of image; converted via (u, 1-v).
"""

import math
import bmesh
import bpy
from mathutils import Vector, Matrix

# ---------------- pure Python 3D vector helpers ----------------

def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vscale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def vdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def vlen(a):
    return math.sqrt(vdot(a, a))


def vnorm(a):
    l = vlen(a)
    if l < 1e-12:
        return (0.0, 1.0, 0.0)
    return (a[0] / l, a[1] / l, a[2] / l)


def vlerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def to_b(p):
    return Vector((p[0], -p[2], p[1]))


def from_b(v):
    return (v.x, v.z, -v.y)


def rotate_point_x(p, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c)


def rotate_point_y(p, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c)


def rotate_point_z(p, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])


def rot_point(p, axis, deg):
    if axis == "x":
        return rotate_point_x(p, deg)
    if axis == "y":
        return rotate_point_y(p, deg)
    return rotate_point_z(p, deg)


class Builder:
    def __init__(self, name: str, mats: dict):
        self.name = name
        self.mats = mats
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.mat_slots: list[str] = []
        self.mat_map: dict[str, int] = {}

    def mat_idx(self, m: str) -> int:
        if m not in self.mat_map:
            if m not in self.mats:
                raise KeyError(f"Material '{m}' not registered on {self.name}")
            self.mat_map[m] = len(self.mat_slots)
            self.mat_slots.append(m)
        return self.mat_map[m]

    def poly(self, pts, uvs, mat: str, smooth: bool = True, hint=None):
        # Filter consecutive near-duplicate points
        clean_p = []
        clean_uv = []
        for p, uv in zip(pts, uvs):
            if not clean_p or vlen(vsub(p, clean_p[-1])) > 1e-6:
                clean_p.append(tuple(p))
                clean_uv.append(tuple(uv))
        if len(clean_p) > 2 and vlen(vsub(clean_p[0], clean_p[-1])) < 1e-6:
            clean_p.pop()
            clean_uv.pop()
        if len(clean_p) < 3:
            return

        if hint is not None:
            # find non-degenerate cross
            n = (0.0, 0.0, 0.0)
            for i in range(1, len(clean_p) - 1):
                c = vcross(vsub(clean_p[i], clean_p[0]), vsub(clean_p[i + 1], clean_p[0]))
                if vlen(c) > 1e-10:
                    n = c
                    break
            if vdot(n, hint) < 0.0:
                clean_p = list(reversed(clean_p))
                clean_uv = list(reversed(clean_uv))

        bverts = []
        for p in clean_p:
            bv = self.bm.verts.new(to_b(p))
            bverts.append(bv)
        try:
            f = self.bm.faces.new(bverts)
        except ValueError:
            return None
        f.material_index = self.mat_idx(mat)
        f.smooth = smooth
        for loop, uv in zip(f.loops, clean_uv):
            loop[self.uv_layer].uv = (uv[0], 1.0 - uv[1])
        return f

    def quad(self, p0, p1, p2, p3, mat: str, uv_tile: float = 1.0, smooth: bool = True, hint=None,
             uvs=None, mat_uv_meters: bool = True):
        if uvs is None:
            # Metric UVs derived from edge lengths (V runs along p0->p3 direction)
            w = (vlen(vsub(p1, p0)) + vlen(vsub(p2, p3))) * 0.5 / uv_tile
            h = (vlen(vsub(p3, p0)) + vlen(vsub(p2, p1))) * 0.5 / uv_tile
            # v=1 at p0/p1 (lower edge), v=0 at p3/p2 (upper edge) for walls
            uvs = [(0.0, h), (w, h), (w, 0.0), (0.0, 0.0)]
        self.poly([p0, p1, p2, p3], list(uvs), mat, smooth=smooth, hint=hint)

    def box(self, center, size, mat: str, bevel: float = 0.0, seg: int = 2, hint_out: bool = True,
            face_mats: dict | None = None, mat_inner=None, uv_tile: float = 1.0, skip_dirs=()):
        """Axis-aligned box with optional per-direction face materials or inner-face material."""
        cx, cy, cz = center
        sx, sy, sz = size[0], size[1], size[2]
        if sx < 1e-5 or sy < 1e-5 or sz < 1e-5:
            return
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5

        if bevel > 0.0:
            # Create cube in Blender coordinates: Blender size = (sx_godot, sz_godot, sy_godot).
            tb = bmesh.new()
            bmesh.ops.create_cube(tb, size=1.0)
            for v in tb.verts:
                v.co = Vector((v.co.x * sx, v.co.y * sz, v.co.z * sy))
            bmesh.ops.bevel(tb, geom=list(tb.edges), offset=min(bevel, min(sx, sy, sz) * 0.45),
                            segments=seg, profile=0.5, affect="EDGES")
            # Convert vertices and normals properly back to Godot coords via from_b, then translate center.
            tb.normal_update()
            for f in tb.faces:
                gpts = []
                for v in f.verts:
                    gb = from_b(v.co)
                    gpts.append((gb[0] + cx, gb[1] + cy, gb[2] + cz))
                n_g = from_b(f.normal)
                an = (abs(n_g[0]), abs(n_g[1]), abs(n_g[2]))
                fm_key = ("+X" if n_g[0] > 0.5 else "-X" if n_g[0] < -0.5 else
                          "+Y" if n_g[1] > 0.5 else "-Y" if n_g[1] < -0.5 else
                          "+Z" if n_g[2] > 0.5 else "-Z")
                if fm_key in skip_dirs:
                    continue
                m_use = face_mats.get(fm_key, mat) if face_mats else mat
                # Planar metric UVs in Godot coords
                uvs = []
                for g in gpts:
                    if an[0] >= an[1] and an[0] >= an[2]:
                        u, v = g[2] / uv_tile, g[1] / uv_tile
                    elif an[1] >= an[0] and an[1] >= an[2]:
                        u, v = g[0] / uv_tile, g[2] / uv_tile
                    else:
                        u, v = g[0] / uv_tile, g[1] / uv_tile
                    uvs.append((u, v))
                h = vnorm(n_g)
                self.poly(gpts, uvs, m_use, smooth=True, hint=h)
            tb.free()
            return

        x0, x1 = cx - hx, cx + hx
        y0, y1 = cy - hy, cy + hy
        z0, z1 = cz - hz, cz + hz
        fm = face_mats or {}

        def choose(dir_key, outer_mat):
            if dir_key in fm:
                return fm[dir_key]
            if mat_inner is not None and mat_inner[0] == dir_key:
                return mat_inner[1]
            return outer_mat

        # Each entry: dir_key, 4 CCW pts (computed then oriented via hint), uvs in metric meters
        ux, uy, uz = sx / uv_tile, sy / uv_tile, sz / uv_tile
        faces = [
            ("+Z", [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], [(0, uz), (ux, uz), (ux, 0), (0, 0)], (0, 0, 1)),
            ("-Z", [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], [(0, uz), (ux, uz), (ux, 0), (0, 0)], (0, 0, -1)),
            ("+X", [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], [(0, uz), (uz, uz), (uz, 0), (0, 0)], (1, 0, 0)),
            ("-X", [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], [(0, uz), (uz, uz), (uz, 0), (0, 0)], (-1, 0, 0)),
            ("+Y", [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], [(0, 0), (ux, 0), (ux, uz), (0, uz)], (0, 1, 0)),
            ("-Y", [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], [(0, 0), (ux, 0), (ux, uz), (0, uz)], (0, -1, 0)),
        ]
        for dkey, pts, uvs, h in faces:
            if dkey in skip_dirs:
                continue
            m_use = fm.get(dkey, mat)
            # interior-specific material mapping: when mat_inner tuple given as (face_key, inner_mat)
            self.poly(pts, uvs, m_use, smooth=True, hint=h)

    def subdiv_quad(self, p0, p1, p2, p3, mat: str, max_step: float = 0.34, uv_scale: float = 1.0,
                    hint=None):
        """Grid-subdivided quad with <= max_step metre cells and metric UVs."""
        e_u = vlen(vsub(p1, p0))
        e_v = vlen(vsub(p3, p0))
        nu = max(1, int(math.ceil(e_u / max_step)))
        nv = max(1, int(math.ceil(e_v / max_step)))
        w_m = e_u * uv_scale
        h_m = e_v * uv_scale
        for iv in range(nv):
            v0, v1 = iv / nv, (iv + 1) / nv
            l0, r0 = vlerp(p0, p3, v0), vlerp(p1, p2, v0)
            l1, r1 = vlerp(p0, p3, v1), vlerp(p1, p2, v1)
            for iu in range(nu):
                u0, u1 = iu / nu, (iu + 1) / nu
                q = [vlerp(l0, r0, u0), vlerp(l0, r0, u1), vlerp(l1, r1, u1), vlerp(l1, r1, u0)]
                uv = [(u0 * w_m, h_m * (1 - v0)), (u1 * w_m, h_m * (1 - v0)),
                      (u1 * w_m, h_m * (1 - v1)), (u0 * w_m, h_m * (1 - v1))]
                self.poly(q, uv, mat, smooth=True, hint=hint)

    def tube_path(self, points, radius: float, sides: int, mat: str, closed_loop: bool = False,
                  cap_ends: bool = True):
        """Sweep a tube along 3D points with parallel-transport frames. Metric UVs."""
        n = len(points)
        if n < 2:
            return
        # Tangents
        tangents = []
        for i in range(n):
            if closed_loop:
                p_prev = points[(i - 1) % n]
                p_next = points[(i + 1) % n]
            else:
                p_prev = points[max(0, i - 1)]
                p_next = points[min(n - 1, i + 1)]
            tangents.append(vnorm(vsub(p_next, p_prev)))

        # Initial normal
        t0 = tangents[0]
        ref = (0.0, 1.0, 0.0) if abs(t0[1]) < 0.9 else (1.0, 0.0, 0.0)
        normals = [vnorm(vcross(t0, ref))]
        for i in range(1, n):
            t = tangents[i]
            np_prev = normals[-1]
            proj = vsub(np_prev, vscale(t, vdot(np_prev, t)))
            if vlen(proj) < 1e-6:
                proj = vnorm(vcross(t, ref))
            normals.append(vnorm(proj))
        if closed_loop:
            # blend seam normal smoothly to avoid twist jump at seam
            n_last = normals[-1]
            n_first = normals[0]
            # ensure consistent orientation via binormal cross check
            pass

        rings = []
        binorms = [vnorm(vcross(tangents[i], normals[i])) for i in range(n)]
        arc = 0.0
        arcs = [0.0]
        for i in range(1, n):
            arc += vlen(vsub(points[i], points[i - 1]))
            arcs.append(arc)

        for i in range(n):
            ring = []
            for j in range(sides):
                a = (float(j) / sides) * 2.0 * math.pi
                off = vadd(vscale(normals[i], math.cos(a) * radius), vscale(binorms[i], math.sin(a) * radius))
                ring.append(vadd(points[i], off))
            rings.append(ring)

        seg_count = n if closed_loop else (n - 1)
        for i in range(seg_count):
            ni = (i + 1) % n
            seg_mid_axis = vlerp(points[i], points[ni], 0.5)
            v_next = arcs[i] if not (closed_loop and ni == 0) else (arc + vlen(vsub(points[0], points[-1])))
            for j in range(sides):
                nj = (j + 1) % sides
                p0, p1 = rings[i][j], rings[i][nj]
                p2, p3 = rings[ni][nj], rings[ni][j]
                u0 = (float(j) / sides) * (2.0 * math.pi * radius)
                u1 = (float(j + 1) / sides) * (2.0 * math.pi * radius)
                mid_pt = vscale(vadd(vadd(p0, p1), vadd(p2, p3)), 0.25)
                hint = vsub(mid_pt, seg_mid_axis)
                uvs = [(u0, v_next), (u1, v_next), (u1, arcs[i]), (u0, arcs[i])]
                self.poly([p0, p1, p2, p3], uvs, mat, smooth=True, hint=hint)

        if cap_ends and not closed_loop:
            # fan caps
            for end_i, sgn in ((0, -1.0), (n - 1, 1.0)):
                c = points[end_i]
                t = vscale(tangents[end_i], sgn)
                ring = rings[end_i]
                for j in range(sides):
                    nj = (j + 1) % sides
                    self.poly([c, ring[j], ring[nj]], [(0.5, 0.5), (0, 1), (1, 1)], mat, smooth=False, hint=t)

    def cyl_between(self, a, b, radius: float, sides: int, mat: str, cap_mat: str | None = None):
        self.tube_path([a, b], radius, sides, mat, closed_loop=False, cap_ends=False)
        # Build caps explicitly with material
        ax = vsub(b, a)
        t = vnorm(ax)
        ref = (0.0, 1.0, 0.0) if abs(t[1]) < 0.9 else (1.0, 0.0, 0.0)
        n = vnorm(vcross(t, ref))
        bn = vnorm(vcross(t, n))
        cm = cap_mat if cap_mat is not None else mat
        ring_a, ring_b = [], []
        for j in range(sides):
            ang = (j / sides) * 2.0 * math.pi
            off = vadd(vscale(n, math.cos(ang) * radius), vscale(bn, math.sin(ang) * radius))
            ring_a.append(vadd(a, off))
            ring_b.append(vadd(b, off))
        for j in range(sides):
            nj = (j + 1) % sides
            self.poly([a, ring_a[nj], ring_a[j]], [(0.5, 0.5), (0, 0), (1, 0)], cm, smooth=False, hint=vscale(t, -1.0))
            self.poly([b, ring_b[j], ring_b[nj]], [(0.5, 0.5), (0, 0), (1, 0)], cm, smooth=False, hint=t)

    def loft_sections(self, rings: list, mat_fn, closed_ring: bool = True, cap_start=True, cap_end=True,
                      smooth: bool = True, cap_mat: str | None = None):
        """rings: list of lists of (x, y, z) points (equal length per ring).
        mat_fn(i_seg, avg_y, p_mid, normal_approx) -> material name per side strip.
        """
        n_r = len(rings)
        n_p = len(rings[0])
        for i in range(n_r - 1):
            r0, r1 = rings[i], rings[i + 1]
            c0 = (sum(p[0] for p in r0) / n_p, sum(p[1] for p in r0) / n_p, sum(p[2] for p in r0) / n_p)
            c1 = (sum(p[0] for p in r1) / n_p, sum(p[1] for p in r1) / n_p, sum(p[2] for p in r1) / n_p)
            c_axis = vlerp(c0, c1, 0.5)
            seg_n = n_p if closed_ring else n_p - 1
            for j in range(seg_n):
                nj = (j + 1) % n_p
                p0, p1 = r0[j], r0[nj]
                p2, p3 = r1[nj], r1[j]
                avg_y = (p0[1] + p1[1] + p2[1] + p3[1]) * 0.25
                pm = vscale(vadd(vadd(p0, p1), vadd(p2, p3)), 0.25)
                hint = vsub(pm, c_axis)
                # fallback horizontal outward if hint degenerate
                if vlen(hint) < 1e-5:
                    hint = (0.0, 1.0, 0.0)
                n_approx = vnorm(vcross(vsub(p1, p0), vsub(p3, p0)))
                if vdot(n_approx, hint) < 0.0:
                    n_approx = vscale(n_approx, -1.0)
                m_use = mat_fn(j, avg_y, pm, n_approx, i)
                w_u = vlen(vsub(p1, p0))
                h_v = vlen(vsub(p3, p0))
                self.poly([p0, p1, p2, p3], [(0, h_v), (w_u, h_v), (w_u, 0), (0, 0)], m_use, smooth=smooth, hint=hint)

        cm = cap_mat
        for do_cap, ring, sgn in ((cap_start, rings[0], -1.0), (cap_end, rings[-1], 1.0)):
            if not do_cap:
                continue
            c = (sum(p[0] for p in ring) / n_p, sum(p[1] for p in ring) / n_p, sum(p[2] for p in ring) / n_p)
            m_cap = cm if cm else mat_fn(0, c[1], c, (0, 0, sgn), 0)
            # ring centroid fan
            tdir = vsub(ring[1], ring[0])
            hint_n = vnorm(vcross(vsub(ring[1], ring[0]), vsub(ring[2], ring[0])))
            # choose direction along z sign relative to neighbor ring
            if sgn < 0:
                hint_z = -1.0 if c[2] <= sum(p[2] for p in ring) / n_p else 1.0
            z_hint = (0.0, 0.0, sgn)
            for j in range(n_p):
                nj = (j + 1) % n_p
                self.poly([c, ring[j], ring[nj]], [(0.5, 0.5), (0.0, 1.0), (1.0, 1.0)], m_cap, smooth=False, hint=z_hint)

    def wall_rect_holes(self, plane_axis: str, fixed_coord: float, thickness: float,
                        u0: float, u1: float, v0: float, v1: float,
                        holes: list, mat_outer: str, mat_inner: str = None,
                        face_normal_sign: float = 1.0, bevel: float = 0.0):
        """Guillotine decomposition of a rectangle (u0..u1, v0..v1) minus rectangular holes [(hu0,hu1,hv0,hv1)].
        plane_axis='x' -> wall normal X (u=z, v=y, thickness along x).
        plane_axis='z' -> wall normal Z (u=x, v=y, thickness along z).
        Each cell is a solid box; interior/exterior main faces receive mat_outer / mat_inner.
        """
        ys = sorted(set([v0, v1] + [max(v0, min(v1, h[2])) for h in holes] + [max(v0, min(v1, h[3])) for h in holes]))
        half_t = thickness * 0.5

        for i in range(len(ys) - 1):
            ya, yb = ys[i], ys[i + 1]
            if yb - ya < 1e-5:
                continue
            ymid = (ya + yb) * 0.5
            active = []
            for h in holes:
                hu0, hu1, hv0, hv1 = h[0], h[1], h[2], h[3]
                if hv0 <= ymid <= hv1:
                    active.append((max(u0, hu0), min(u1, hu1)))
            active = [a for a in active if a[1] - a[0] > 1e-5]
            active.sort(key=lambda a: a[0])

            # Merge overlapping active intervals
            merged = []
            for a in active:
                if not merged or a[0] > merged[-1][1] + 1e-5:
                    merged.append(list(a))
                else:
                    merged[-1][1] = max(merged[-1][1], a[1])
            solid_u = []
            cur = u0
            for a in merged:
                if a[0] > cur + 1e-4:
                    solid_u.append((cur, a[0]))
                cur = max(cur, a[1])
            if u1 > cur + 1e-4:
                solid_u.append((cur, u1))

            for ua, ub in solid_u:
                um = (ua + ub) * 0.5
                usz = ub - ua
                if plane_axis == "x":
                    c = (fixed_coord, (ya + yb) * 0.5, um)
                    sz = (thickness, yb - ya, usz)
                    fm = {}
                    if face_normal_sign > 0:
                        fm["+X"] = mat_outer
                        if mat_inner:
                            fm["-X"] = mat_inner
                    else:
                        fm["-X"] = mat_outer
                        if mat_inner:
                            fm["+X"] = mat_inner
                else:
                    c = (um, (ya + yb) * 0.5, fixed_coord)
                    sz = (usz, yb - ya, thickness)
                    fm = {}
                    if face_normal_sign > 0:
                        fm["+Z"] = mat_outer
                        if mat_inner:
                            fm["-Z"] = mat_inner
                    else:
                        fm["-Z"] = mat_outer
                        if mat_inner:
                            fm["+Z"] = mat_inner
                self.box(c, sz, mat_outer, bevel=bevel, face_mats=fm if (fm or bevel <= 0) else None)

    def wedge_box(self, center, size, slope_z_rad: float, mat: str):
        """Oriented box rotated about Z (for doorway ramp plates, tilted slats)."""
        cx, cy, cz = center
        sx, sy, sz = size
        local = [
            (-sx / 2, -sy / 2, -sz / 2), (sx / 2, -sy / 2, -sz / 2), (sx / 2, sy / 2, -sz / 2), (-sx / 2, sy / 2, -sz / 2),
            (-sx / 2, -sy / 2, sz / 2), (sx / 2, -sy / 2, sz / 2), (sx / 2, sy / 2, sz / 2), (-sx / 2, sy / 2, sz / 2),
        ]
        cr, sr = math.cos(slope_z_rad), math.sin(slope_z_rad)
        pts = []
        for lx, ly, lz in local:
            rx = lx * cr - ly * sr + cx
            ry = lx * sr + ly * cr + cy
            pts.append((rx, ry, lz + cz))
        # 6 quad faces oriented outward via hint from center
        quads = [
            ([pts[4], pts[5], pts[6], pts[7]], (0, 0, 1)),
            ([pts[1], pts[0], pts[3], pts[2]], (0, 0, -1)),
            ([pts[5], pts[1], pts[2], pts[6]], (1, 0, 0)),
            ([pts[0], pts[4], pts[7], pts[3]], (-1, 0, 0)),
            ([pts[7], pts[6], pts[2], pts[3]], (0, 1, 0)),
            ([pts[0], pts[1], pts[5], pts[4]], (0, -1, 0)),
        ]
        # Rotate normal hints by same Z rotation
        for qpts, nh in quads:
            nr = (nh[0] * cr - nh[1] * sr, nh[0] * sr + nh[1] * cr, nh[2])
            w = vlen(vsub(qpts[1], qpts[0]))
            h = vlen(vsub(qpts[3], qpts[0]))
            self.poly(qpts, [(0, h), (w, h), (w, 0), (0, 0)], mat, smooth=False, hint=nr)

    def finish(self, collection, mats_dict, zoo_loc=(0.0, 0.0, 0.0)):
        bmesh.ops.triangulate(self.bm, faces=list(self.bm.faces))
        # Ensure non-degenerate UVs on every triangle (prevents NaN tangents at glTF export)
        for f in self.bm.faces:
            uvs = [l[self.uv_layer].uv for l in f.loops]
            area2 = abs((uvs[1].x - uvs[0].x) * (uvs[2].y - uvs[0].y) - (uvs[2].x - uvs[0].x) * (uvs[1].y - uvs[0].y))
            if area2 < 1e-8:
                self.bm.normal_update()
                ng = from_b(f.normal)
                an = (abs(ng[0]), abs(ng[1]), abs(ng[2]))
                for l in f.loops:
                    g = from_b(l.vert.co)
                    if an[0] >= an[1] and an[0] >= an[2]:
                        u, v = g[2] * 0.5, g[1] * 0.5
                    elif an[1] >= an[0] and an[1] >= an[2]:
                        u, v = g[0] * 0.5, g[2] * 0.5
                    else:
                        u, v = g[0] * 0.5, g[1] * 0.5
                    l[self.uv_layer].uv = (u, 1.0 - v)

        self.bm.normal_update()
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()

        for m_name in self.mat_slots:
            mesh.materials.append(mats_dict[m_name])

        for p in mesh.polygons:
            p.use_smooth = True
        try:
            mesh.set_sharp_from_angle(math.radians(38.0))
        except TypeError:
            mesh.set_sharp_from_angle(angle=math.radians(38.0))
        mesh.update()

        obj = bpy.data.objects.new(self.name, mesh)
        obj.location = to_b(zoo_loc)
        collection.objects.link(obj)
        return obj
