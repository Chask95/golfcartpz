#!/usr/bin/env python3
"""
Procedural 3D mesh & texture generator for Electric Golf Cart (Build 42) — GolfCartB42.

Generates:
  - 42/media/models/Vehicles_GolfCart.txt        (Project Zomboid native mesh, +X left, +Y up, +Z front)
  - 42/media/models/Vehicles_GolfCart_Wheel.txt  (Compact golf-cart turf tire & wheel)
  - 42/media/textures/Vehicles/vehicle_golfcart_shell_white.png
  - 42/media/textures/Vehicles/vehicle_golfcart_shell_green.png
  - 42/media/textures/Vehicles/vehicle_golfcart_shell_cream.png
  - 42/media/textures/Vehicles/vehicle_golfcart_shell_blue.png
  - 42/media/textures/Vehicles/vehicle_golfcart_mask.png
  - 42/media/textures/Vehicles/vehicle_golfcart_lights.png
  - 42/media/textures/Vehicles/vehicle_golfcart_wheel.png

Optionally renders a multi-angle 3D software-rasterized preview PNG when --preview <path> is passed.
Uses Python 3 standard library only (zero external dependencies).
"""

import argparse
import math
import os
import struct
import zlib

# ---------------------------------------------------------------------------
# Pure-Python RGBA PNG writer
# ---------------------------------------------------------------------------

def write_png(path, width, height, pixels_rgba):
    """Write an RGBA bytearray (len = width * height * 4) to a PNG file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # filter type 0 (None)
        start = y * stride
        raw.extend(pixels_rgba[start:start + stride])

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    compressed = zlib.compress(bytes(raw), level=6)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", compressed)
        + chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png)


class Canvas:
    def __init__(self, width, height, bg=(0, 0, 0, 255)):
        self.w = width
        self.h = height
        self.buf = bytearray(bg * (width * height))

    def set_px(self, x, y, rgba):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 4
            self.buf[i] = max(0, min(255, int(rgba[0])))
            self.buf[i + 1] = max(0, min(255, int(rgba[1])))
            self.buf[i + 2] = max(0, min(255, int(rgba[2])))
            self.buf[i + 3] = max(0, min(255, int(rgba[3])))

    def blend_px(self, x, y, rgba):
        if 0 <= x < self.w and 0 <= y < self.h:
            a = rgba[3] / 255.0
            i = (y * self.w + x) * 4
            inv = 1.0 - a
            self.buf[i] = int(self.buf[i] * inv + rgba[0] * a)
            self.buf[i + 1] = int(self.buf[i + 1] * inv + rgba[1] * a)
            self.buf[i + 2] = int(self.buf[i + 2] * inv + rgba[2] * a)
            self.buf[i + 3] = 255

    def fill_rect_uv(self, u0, v0, u1, v1, rgba):
        x0 = max(0, int(round(u0 * self.w)))
        y0 = max(0, int(round(v0 * self.h)))
        x1 = min(self.w, int(round(u1 * self.w)))
        y1 = min(self.h, int(round(v1 * self.h)))
        r, g, b, a = [max(0, min(255, int(c))) for c in rgba]
        row = bytes([r, g, b, a]) * max(0, x1 - x0)
        for y in range(y0, y1):
            idx = (y * self.w + x0) * 4
            self.buf[idx:idx + len(row)] = row

    def fill_grad_uv(self, u0, v0, u1, v1, top_rgba, bot_rgba):
        x0 = max(0, int(round(u0 * self.w)))
        y0 = max(0, int(round(v0 * self.h)))
        x1 = min(self.w, int(round(u1 * self.w)))
        y1 = min(self.h, int(round(v1 * self.h)))
        h = max(1, y1 - y0 - 1)
        for y in range(y0, y1):
            t = (y - y0) / h
            c = [int(top_rgba[k] * (1.0 - t) + bot_rgba[k] * t) for k in range(4)]
            row = bytes(c) * max(0, x1 - x0)
            idx = (y * self.w + x0) * 4
            self.buf[idx:idx + len(row)] = row

    def stroke_rect_uv(self, u0, v0, u1, v1, thickness_px, rgba):
        x0 = max(0, int(round(u0 * self.w)))
        y0 = max(0, int(round(v0 * self.h)))
        x1 = min(self.w, int(round(u1 * self.w)))
        y1 = min(self.h, int(round(v1 * self.h)))
        for y in range(y0, y1):
            for x in range(x0, x1):
                if (x - x0) < thickness_px or (x1 - 1 - x) < thickness_px or (y - y0) < thickness_px or (y1 - 1 - y) < thickness_px:
                    self.set_px(x, y, rgba)

    def fill_circle_px(self, cx, cy, radius, rgba, radial_falloff=None):
        x0 = max(0, int(cx - radius - 1))
        x1 = min(self.w - 1, int(cx + radius + 1))
        y0 = max(0, int(cy - radius - 1))
        y1 = min(self.h - 1, int(cy + radius + 1))
        r2 = radius * radius
        for y in range(y0, y1 + 1):
            dy = y - cy
            for x in range(x0, x1 + 1):
                dx = x - cx
                d2 = dx * dx + dy * dy
                if d2 <= r2:
                    if radial_falloff:
                        t = math.sqrt(d2) / max(1e-6, radius)
                        c = [int(rgba[k] * (1.0 - t) + radial_falloff[k] * t) for k in range(4)]
                        self.set_px(x, y, c)
                    else:
                        self.set_px(x, y, rgba)

    def save(self, path):
        write_png(path, self.w, self.h, self.buf)


# ---------------------------------------------------------------------------
# 3D Mesh Builder (Project Zomboid native .txt format)
# Axes: +X = Left (driver), +Y = Up, +Z = Front
# Winding: CCW (right-handed, (v1-v0)x(v2-v0) dot normal > 0)
# UV: u in [0,1] left->right, v in [0,1] top->bottom
# ---------------------------------------------------------------------------

def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])

def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])

def v_scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)

def v_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )

def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

def v_norm(a):
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if l < 1e-9:
        return (0.0, 1.0, 0.0)
    return (a[0] / l, a[1] / l, a[2] / l)


class PZMesh:
    def __init__(self, name):
        self.name = name
        self.verts = []   # (x, y, z)
        self.norms = []   # (nx, ny, nz)
        self.uvs = []     # (u, v)
        self.faces = []   # (i0, i1, i2)

    def add_vert(self, p, n, uv):
        idx = len(self.verts)
        self.verts.append(p)
        self.norms.append(n)
        self.uvs.append(uv)
        return idx

    def add_tri(self, p0, p1, p2, uv0, uv1, uv2, n0=None, n1=None, n2=None):
        e1 = v_sub(p1, p0)
        e2 = v_sub(p2, p0)
        fn = v_norm(v_cross(e1, e2))
        if n0 is None:
            n0 = n1 = n2 = fn
        else:
            # Ensure triangle winding matches the supplied outward normal
            if v_dot(v_cross(e1, e2), n0) < 0:
                p1, p2 = p2, p1
                uv1, uv2 = uv2, uv1
                n1, n2 = n2, n1
        i0 = self.add_vert(p0, n0, uv0)
        i1 = self.add_vert(p1, n1, uv1)
        i2 = self.add_vert(p2, n2, uv2)
        self.faces.append((i0, i1, i2))

    def add_quad(self, p0, p1, p2, p3, uv_rect, flip_u=False, flip_v=False, double_sided=False):
        """Add CCW quad p0->p1->p2->p3 mapped to uv_rect=(u0,v0,u1,v1)."""
        u0, v0, u1, v1 = uv_rect
        if flip_u:
            u0, u1 = u1, u0
        if flip_v:
            v0, v1 = v1, v0
        # p0=BL, p1=BR, p2=TR, p3=TL -> standard CCW from viewer
        t0, t1, t2, t3 = (u0, v1), (u1, v1), (u1, v0), (u0, v0)
        self.add_tri(p0, p1, p2, t0, t1, t2)
        self.add_tri(p0, p2, p3, t0, t2, t3)
        if double_sided:
            self.add_tri(p0, p2, p1, t0, t2, t1)
            self.add_tri(p0, p3, p2, t0, t3, t2)

    def add_box(self, x0, y0, z0, x1, y1, z1, uv_all,
                uv_top=None, uv_bot=None, uv_front=None, uv_back=None, uv_left=None, uv_right=None,
                skip=()):
        """Add an axis-aligned box with outward CCW faces."""
        # 8 corners: x0 < x1 (+X left), y0 < y1 (+Y up), z0 < z1 (+Z front)
        # Front (+Z): normal (0,0,+1)
        if "front" not in skip:
            self.add_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv_front or uv_all)
        # Back (-Z): normal (0,0,-1)
        if "back" not in skip:
            self.add_quad((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), uv_back or uv_all)
        # Left (+X): normal (+1,0,0)
        if "left" not in skip:
            self.add_quad((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), uv_left or uv_all)
        # Right (-X): normal (-1,0,0)
        if "right" not in skip:
            self.add_quad((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), uv_right or uv_all)
        # Top (+Y): normal (0,+1,0)
        if "top" not in skip:
            self.add_quad((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), uv_top or uv_all)
        # Bottom (-Y): normal (0,-1,0)
        if "bottom" not in skip:
            self.add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv_bot or uv_all)

    def add_prism_x(self, x0, x1, profile_zy, uv_side, uv_caps=None, uv_top=None, uv_front=None, uv_back=None):
        """
        Extrude a convex/simple 2D polygon in the (Z, Y) plane along X from x0 to x1.
        profile_zy: list of (z, y) vertices ordered COUNTER-CLOCKWISE when viewed from +X (left side).
        Let's verify: from +X looking toward -X, +Z is right? Wait:
          In right-handed (X, Y, Z): +X cross +Y = +Z, so looking from +X toward origin,
          +Y is UP and +Z is LEFT! So CCW from +X goes in decreasing-Z on top, increasing-Z on bottom.
        We auto-orient the polygon so outward normals are ALWAYS guaranteed!
        """
        # Compute signed area in (Z, Y) plane:
        # For a square (1,0)->(1,1)->(0,1)->(0,0) (CCW in Z-right, Y-up):
        #   area2 = sum(z_a * y_b - z_b * y_a) > 0.
        # In 3D (X, Y, Z), edge a->b along perimeter has (0, dy, dz).
        # With area2 > 0:
        #   Left cap (+X): fan (c, p_b, p_a) has normal (+1, 0, 0).
        #   Right cap (-X): fan (c, p_a, p_b) has normal (-1, 0, 0).
        #   Perimeter edge a->b has outward normal (0, -dz, +dy).
        #   (Check top edge (1,1)->(0,1): dy=0, dz=-1 -> normal (0, +1, 0) UP!
        #    Check front edge (1,0)->(1,1): dy=+1, dz=0 -> normal (0, 0, +1) FRONT!)
        n = len(profile_zy)
        area2 = 0.0
        for i in range(n):
            z_a, y_a = profile_zy[i]
            z_b, y_b = profile_zy[(i + 1) % n]
            area2 += (z_a * y_b - z_b * y_a)
        pts = list(profile_zy)
        if area2 < 0:
            pts.reverse()

        zs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        zmin, zmax = min(zs), max(zs)
        ymin, ymax = min(ys), max(ys)
        dz_span = max(1e-6, zmax - zmin)
        dy_span = max(1e-6, ymax - ymin)

        def map_zy_uv(z, y, rect):
            u0, v0, u1, v1 = rect
            u = u0 + ((z - zmin) / dz_span) * (u1 - u0)
            v = v1 - ((y - ymin) / dy_span) * (v1 - v0)
            return (u, v)

        # Left cap (+X face, normal (+1, 0, 0))
        cap_uv = uv_caps or uv_side
        cz = sum(zs) / n
        cy = sum(ys) / n
        c_left = (x1, cy, cz)
        c_uv = map_zy_uv(cz, cy, cap_uv)
        for i in range(n):
            z_a, y_a = pts[i]
            z_b, y_b = pts[(i + 1) % n]
            p_a = (x1, y_a, z_a)
            p_b = (x1, y_b, z_b)
            self.add_tri(c_left, p_b, p_a, c_uv, map_zy_uv(z_b, y_b, cap_uv), map_zy_uv(z_a, y_a, cap_uv),
                         (1.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 0.0, 0.0))

        # Right cap (-X face, normal (-1, 0, 0))
        c_right = (x0, cy, cz)
        for i in range(n):
            z_a, y_a = pts[i]
            z_b, y_b = pts[(i + 1) % n]
            p_a = (x0, y_a, z_a)
            p_b = (x0, y_b, z_b)
            self.add_tri(c_right, p_a, p_b, c_uv, map_zy_uv(z_a, y_a, cap_uv), map_zy_uv(z_b, y_b, cap_uv),
                         (-1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (-1.0, 0.0, 0.0))

        # Perimeter quads
        for i in range(n):
            z_a, y_a = pts[i]
            z_b, y_b = pts[(i + 1) % n]
            dy = y_b - y_a
            dz = z_b - z_a
            out_n = v_norm((0.0, -dz, dy))

            rect = uv_side
            if out_n[1] > 0.55 and uv_top is not None:
                rect = uv_top
            elif out_n[2] > 0.55 and uv_front is not None:
                rect = uv_front
            elif out_n[2] < -0.55 and uv_back is not None:
                rect = uv_back

            p0 = (x0, y_a, z_a)
            p1 = (x1, y_a, z_a)
            p2 = (x1, y_b, z_b)
            p3 = (x0, y_b, z_b)
            u0, v0, u1, v1 = rect
            self.add_tri(p0, p1, p2, (u0, v1), (u1, v1), (u1, v0), out_n, out_n, out_n)
            self.add_tri(p0, p2, p3, (u0, v1), (u1, v0), (u0, v0), out_n, out_n, out_n)

    def add_tube(self, p_start, p_end, radius, uv_rect, sides=8, cap_start=False, cap_end=False):
        """Add a cylindrical strut/tube between two 3D points."""
        axis = v_sub(p_end, p_start)
        length = math.sqrt(v_dot(axis, axis))
        if length < 1e-6:
            return
        d = v_scale(axis, 1.0 / length)
        ref = (1.0, 0.0, 0.0) if abs(d[0]) < 0.8 else (0.0, 1.0, 0.0)
        u_vec = v_norm(v_cross(d, ref))
        v_vec = v_norm(v_cross(d, u_vec))

        u0, v0, u1, v1 = uv_rect
        ring0 = []
        ring1 = []
        rnorms = []
        for s in range(sides):
            ang = 2.0 * math.pi * s / sides
            ca, sa = math.cos(ang), math.sin(ang)
            n = v_add(v_scale(u_vec, ca), v_scale(v_vec, sa))
            off = v_scale(n, radius)
            ring0.append(v_add(p_start, off))
            ring1.append(v_add(p_end, off))
            rnorms.append(n)

        for s in range(sides):
            sn = (s + 1) % sides
            tu0 = u0 + (s / sides) * (u1 - u0)
            tu1 = u0 + ((s + 1) / sides) * (u1 - u0)
            self.add_tri(ring0[s], ring0[sn], ring1[sn], (tu0, v1), (tu1, v1), (tu1, v0), rnorms[s], rnorms[sn], rnorms[sn])
            self.add_tri(ring0[s], ring1[sn], ring1[s], (tu0, v1), (tu1, v0), (tu0, v0), rnorms[s], rnorms[sn], rnorms[s])

        if cap_start:
            ns = v_scale(d, -1.0)
            cm = ((u0 + u1) * 0.5, (v0 + v1) * 0.5)
            for s in range(sides):
                sn = (s + 1) % sides
                self.add_tri(p_start, ring0[sn], ring0[s], cm, cm, cm, ns, ns, ns)
        if cap_end:
            ne = d
            cm = ((u0 + u1) * 0.5, (v0 + v1) * 0.5)
            for s in range(sides):
                sn = (s + 1) % sides
                self.add_tri(p_end, ring1[s], ring1[sn], cm, cm, cm, ne, ne, ne)

    def add_torus(self, center, normal_axis, major_r, minor_r, uv_rect, seg_major=14, seg_minor=6):
        """Add a 3D torus (great for steering wheel!)."""
        d = v_norm(normal_axis)
        ref = (0.0, 1.0, 0.0) if abs(d[1]) < 0.8 else (1.0, 0.0, 0.0)
        u_vec = v_norm(v_cross(d, ref))
        v_vec = v_norm(v_cross(d, u_vec))
        u0, v0, u1, v1 = uv_rect

        rings = []
        norms = []
        for i in range(seg_major):
            theta = 2.0 * math.pi * i / seg_major
            radial = v_add(v_scale(u_vec, math.cos(theta)), v_scale(v_vec, math.sin(theta)))
            c_ring = v_add(center, v_scale(radial, major_r))
            r_pts = []
            r_ns = []
            for j in range(seg_minor):
                phi = 2.0 * math.pi * j / seg_minor
                n = v_add(v_scale(radial, math.cos(phi)), v_scale(d, math.sin(phi)))
                r_pts.append(v_add(c_ring, v_scale(n, minor_r)))
                r_ns.append(n)
            rings.append(r_pts)
            norms.append(r_ns)

        for i in range(seg_major):
            inext = (i + 1) % seg_major
            for j in range(seg_minor):
                jnext = (j + 1) % seg_minor
                self.add_tri(
                    rings[i][j], rings[inext][j], rings[inext][jnext],
                    (u0, v0), (u1, v0), (u1, v1),
                    norms[i][j], norms[inext][j], norms[inext][jnext],
                )
                self.add_tri(
                    rings[i][j], rings[inext][jnext], rings[i][jnext],
                    (u0, v0), (u1, v1), (u0, v1),
                    norms[i][j], norms[inext][jnext], norms[i][jnext],
                )

    def write_fbx_ascii(self, path):
        """
        Export an ASCII FBX 7.4.0 file matching vanilla Project Zomboid Build 42
        Vehicles_SmallCar.fbx conventions (dual UV layers for vehicle_norandom_multiuv,
        PreRotation = (-90, 0, 0), exact coordinate & UV bijection).
        """
        os.makedirs(os.path.dirname(path), exist_ok=True)

        # Coordinate transform proven digit-for-digit against vanilla Vehicles_SmallCar.fbx:
        #   (x_pz, y_pz, z_pz) -> (-x_pz, +z_pz, +y_pz) with PreRotation=(-90, 0, 0)
        #   Determinant = +1 (preserves CCW winding).
        #   UV V-axis flipped: v_fbx = 1.0 - v_img.
        v_nums = []
        for x, y, z in self.verts:
            v_nums.append(f"{-x:.6f},{z:.6f},{y:.6f}")

        pvi_nums = []
        n_nums = []
        uv_nums = []
        uv_idx = []
        for i0, i1, i2 in self.faces:
            pvi_nums.append(f"{i0},{i1},{-(i2 + 1)}")
            for vi in (i0, i1, i2):
                nx, ny, nz = self.norms[vi]
                n_nums.append(f"{-nx:.6f},{nz:.6f},{ny:.6f}")
                u, v = self.uvs[vi]
                uv_nums.append(f"{u:.6f},{1.0 - v:.6f}")
                uv_idx.append(str(len(uv_idx)))

        def wrap_csv(items, per_line=18):
            return ",\n\t\t\t\t".join(",".join(items[i:i + per_line]) for i in range(0, len(items), per_line))

        n_verts_floats = len(self.verts) * 3
        n_pvi = len(self.faces) * 3
        n_norm_floats = n_pvi * 3
        n_uv_floats = n_pvi * 2

        geom_id = 1000001
        model_id = 1000002
        mat_id = 1000003

        fbx = f"""; FBX 7.4.0 project file
; Generated by tools/build_golfcart_assets.py for Project Zomboid Build 42
; ----------------------------------------------------

FBXHeaderExtension:  {{
\tFBXHeaderVersion: 1003
\tFBXVersion: 7400
\tCreator: "GolfCartB42 Procedural Exporter"
}}
GlobalSettings:  {{
\tVersion: 1000
\tProperties70:  {{
\t\tP: "UpAxis", "int", "Integer", "",1
\t\tP: "UpAxisSign", "int", "Integer", "",1
\t\tP: "FrontAxis", "int", "Integer", "",2
\t\tP: "FrontAxisSign", "int", "Integer", "",1
\t\tP: "CoordAxis", "int", "Integer", "",0
\t\tP: "CoordAxisSign", "int", "Integer", "",1
\t\tP: "OriginalUpAxis", "int", "Integer", "",2
\t\tP: "OriginalUpAxisSign", "int", "Integer", "",1
\t\tP: "UnitScaleFactor", "double", "Number", "",1.0
\t\tP: "OriginalUnitScaleFactor", "double", "Number", "",1.0
\t}}
}}

Documents:  {{
\tCount: 1
\tDocument: 1000000, "", "Scene" {{
\t\tRootNode: 0
\t}}
}}

References:  {{
}}

Definitions:  {{
\tVersion: 100
\tCount: 4
\tObjectType: "GlobalSettings" {{
\t\tCount: 1
\t}}
\tObjectType: "Model" {{
\t\tCount: 1
\t}}
\tObjectType: "Geometry" {{
\t\tCount: 1
\t}}
\tObjectType: "Material" {{
\t\tCount: 1
\t}}
}}

Objects:  {{
\tGeometry: {geom_id}, "Geometry::{self.name}", "Mesh" {{
\t\tVertices: *{n_verts_floats} {{
\t\t\ta: {wrap_csv(v_nums, 8)}
\t\t}}
\t\tPolygonVertexIndex: *{n_pvi} {{
\t\t\ta: {wrap_csv(pvi_nums, 12)}
\t\t}}
\t\tGeometryVersion: 124
\t\tLayerElementNormal: 0 {{
\t\t\tVersion: 102
\t\t\tName: ""
\t\t\tMappingInformationType: "ByPolygonVertex"
\t\t\tReferenceInformationType: "Direct"
\t\t\tNormals: *{n_norm_floats} {{
\t\t\t\ta: {wrap_csv(n_nums, 8)}
\t\t\t}}
\t\t}}
\t\tLayerElementUV: 0 {{
\t\t\tVersion: 101
\t\t\tName: "UVChannel_1"
\t\t\tMappingInformationType: "ByPolygonVertex"
\t\t\tReferenceInformationType: "IndexToDirect"
\t\t\tUV: *{n_uv_floats} {{
\t\t\t\ta: {wrap_csv(uv_nums, 10)}
\t\t\t}}
\t\t\tUVIndex: *{n_pvi} {{
\t\t\t\ta: {wrap_csv(uv_idx, 24)}
\t\t\t}}
\t\t}}
\t\tLayerElementUV: 1 {{
\t\t\tVersion: 101
\t\t\tName: "UVChannel_2"
\t\t\tMappingInformationType: "ByPolygonVertex"
\t\t\tReferenceInformationType: "IndexToDirect"
\t\t\tUV: *{n_uv_floats} {{
\t\t\t\ta: {wrap_csv(uv_nums, 10)}
\t\t\t}}
\t\t\tUVIndex: *{n_pvi} {{
\t\t\t\ta: {wrap_csv(uv_idx, 24)}
\t\t\t}}
\t\t}}
\t\tLayerElementMaterial: 0 {{
\t\t\tVersion: 101
\t\t\tName: ""
\t\t\tMappingInformationType: "AllSame"
\t\t\tReferenceInformationType: "IndexToDirect"
\t\t\tMaterials: *1 {{
\t\t\t\ta: 0
\t\t\t}}
\t\t}}
\t\tLayer: 0 {{
\t\t\tVersion: 100
\t\t\tLayerElement:  {{
\t\t\t\tType: "LayerElementNormal"
\t\t\t\tTypedIndex: 0
\t\t\t}}
\t\t\tLayerElement:  {{
\t\t\t\tType: "LayerElementMaterial"
\t\t\t\tTypedIndex: 0
\t\t\t}}
\t\t\tLayerElement:  {{
\t\t\t\tType: "LayerElementUV"
\t\t\t\tTypedIndex: 0
\t\t\t}}
\t\t}}
\t\tLayer: 1 {{
\t\t\tVersion: 100
\t\t\tLayerElement:  {{
\t\t\t\tType: "LayerElementUV"
\t\t\t\tTypedIndex: 1
\t\t\t}}
\t\t}}
\t}}
\tModel: {model_id}, "Model::{self.name}", "Mesh" {{
\t\tVersion: 232
\t\tProperties70:  {{
\t\t\tP: "PreRotation", "Vector3D", "Vector", "",-90,0,0
\t\t\tP: "RotationActive", "bool", "", "",1
\t\t\tP: "InheritType", "enum", "", "",1
\t\t\tP: "Lcl Translation", "Lcl Translation", "", "A",0,0,0
\t\t\tP: "Lcl Rotation", "Lcl Rotation", "", "A",0,0,0
\t\t\tP: "Lcl Scaling", "Lcl Scaling", "", "A",1,1,1
\t\t}}
\t\tShading: T
\t\tCulling: "CullingOff"
\t}}
\tMaterial: {mat_id}, "Material::GolfCartMat", "" {{
\t\tVersion: 102
\t\tShadingModel: "phong"
\t\tMultiLayer: 0
\t\tProperties70:  {{
\t\t\tP: "DiffuseColor", "Color", "", "A",0.8,0.8,0.8
\t\t}}
\t}}
}}

Connections:  {{
\tC: "OO",{model_id},0
\tC: "OO",{geom_id},{model_id}
\tC: "OO",{mat_id},{model_id}
}}
"""
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(fbx)

    def write_pz_txt(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        out = [
            "# Project Zomboid Mesh",
            "# File Version:",
            "1.00000000",
            "# Model Name:",
            self.name,
            "# Vertex Stride Element Count:",
            "3",
            "# Vertex Stride Size (in bytes):",
            "76",
            "# Vertex Stride Data:",
            "# (Int)    Offset",
            "# (String) Type",
            "0",
            "VertexArray",
            "12",
            "NormalArray",
            "24",
            "TextureCoordArray",
            "# Vertex Count:",
            str(len(self.verts)),
            "# Vertex Buffer:",
        ]
        for (x, y, z), (nx, ny, nz), (u, v) in zip(self.verts, self.norms, self.uvs):
            out.append(f"{x:.6f}, {y:.6f}, {z:.6f}")
            out.append(f"{nx:.6f}, {ny:.6f}, {nz:.6f}")
            out.append(f"{u:.6f}, {v:.6f}")
        out.append("# Number of Faces:")
        out.append(str(len(self.faces)))
        out.append("# Face Data:")
        for i0, i1, i2 in self.faces:
            out.append(f"{i0}, {i1}, {i2}")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out) + "\n")


# ---------------------------------------------------------------------------
# UV Atlas Coordinates (512x512 body atlas)
# ---------------------------------------------------------------------------
# Clean non-overlapping body regions:
UV_BODY_HEAD_TOP = (0.02, 0.02, 0.17, 0.14)  # Clean solid hood top (Mask: Head 255,0,0)
UV_BODY_HEAD     = (0.02, 0.15, 0.17, 0.32)  # Front cowl sides/nose with stripe (Mask: Head 255,0,0)
UV_BODY_MID_TOP  = (0.18, 0.02, 0.33, 0.14)  # Clean solid body paint top (Mask: Neutral)
UV_BODY_MID      = (0.18, 0.15, 0.33, 0.32)  # Side panels with country-club stripe (Mask: Neutral)
UV_BODY_TAIL_TOP = (0.34, 0.02, 0.48, 0.14)  # Clean solid rear top (Mask: Tail 0,255,0)
UV_BODY_TAIL     = (0.34, 0.15, 0.48, 0.32)  # Rear body & flanks with stripe (Mask: Tail 0,255,0)

UV_ROOF        = (0.52, 0.02, 0.98, 0.32)  # Roof canopy (Mask: Roof 0,0,0)
UV_SEAT        = (0.02, 0.36, 0.48, 0.62)  # Vinyl seat + pleats (Mask: Neutral)
UV_GLASS       = (0.53, 0.37, 0.77, 0.61)  # Windshield glass (Mask: Window H 0,128,0)
UV_DASH        = (0.80, 0.36, 0.98, 0.49)  # Dashboard + gauges
UV_GRILLE      = (0.80, 0.50, 0.98, 0.62)  # Front louvered grille

UV_FLOOR       = (0.02, 0.66, 0.24, 0.82)  # Ribbed dark rubber floorboard
UV_BUMPER      = (0.25, 0.66, 0.48, 0.82)  # Matte dark charcoal bumper & trim
UV_METAL_DARK  = (0.02, 0.83, 0.24, 0.98)  # Powder-coated black struts / rails / steering
UV_METAL_CHR   = (0.25, 0.83, 0.36, 0.98)  # Brushed aluminum / chrome accents
UV_CHARGE_PORT = (0.37, 0.83, 0.48, 0.98)  # Electric charging socket & bolt icon

UV_HEADLIGHT_L = (0.54, 0.68, 0.72, 0.80)  # Mask: colZone19 (192, 0, 0)
UV_HEADLIGHT_R = (0.78, 0.68, 0.96, 0.80)  # Mask: colZone18 (64, 0, 0)
UV_TAILLIGHT_L = (0.54, 0.84, 0.72, 0.96)  # Mask: colZone21 (0, 64, 0)
UV_TAILLIGHT_R = (0.78, 0.84, 0.96, 0.96)  # Mask: colZone20 (0, 192, 0)


# ---------------------------------------------------------------------------
# Build 3D Golf Cart Body Mesh
# Bounds: X in [-0.31, +0.31], Y in [-0.36, +0.39], Z in [-0.64, +0.64]
# (At vehicle model.scale = 1.82 -> 1.13 W x 1.36 H x 2.33 L in PZ world units)
# ---------------------------------------------------------------------------

def build_golfcart_body():
    m = PZMesh("Vehicles_GolfCart")

    # 1. Undercarriage steel frame & axles
    m.add_box(-0.20, -0.32, -0.54, 0.20, -0.27, 0.54, UV_METAL_DARK)
    # Front and rear axle tubes (Z = +0.40 and Z = -0.39)
    m.add_tube((-0.24, -0.31, 0.40), (0.24, -0.31, 0.40), 0.020, UV_METAL_DARK, sides=6)
    m.add_tube((-0.24, -0.31, -0.39), (0.24, -0.31, -0.39), 0.025, UV_METAL_DARK, sides=6)
    # Electric motor / differential housing on rear axle
    m.add_box(-0.08, -0.34, -0.44, 0.08, -0.26, -0.33, UV_METAL_DARK)

    # 2. Front & Rear chunky rubberized bumpers
    # Front bumper (Z = +0.585 .. +0.64)
    m.add_box(-0.295, -0.29, 0.585, 0.295, -0.215, 0.640, UV_BUMPER)
    m.add_box(-0.305, -0.285, 0.54, -0.275, -0.22, 0.630, UV_BUMPER)  # Right wrap corner
    m.add_box(0.275, -0.285, 0.54, 0.305, -0.22, 0.630, UV_BUMPER)    # Left wrap corner
    # Rear bumper (Z = -0.64 .. -0.585)
    m.add_box(-0.295, -0.29, -0.640, 0.295, -0.215, -0.585, UV_BUMPER)
    m.add_box(-0.305, -0.285, -0.630, -0.275, -0.22, -0.54, UV_BUMPER)
    m.add_box(0.275, -0.285, -0.630, 0.305, -0.22, -0.54, UV_BUMPER)

    # 3. Floorboard, sloped toe-board, side rocker trim, pedals
    m.add_box(-0.27, -0.275, -0.02, 0.27, -0.235, 0.34, UV_FLOOR)
    # Sloped toe-board rising into front cowl
    m.add_prism_x(-0.26, 0.26, [
        (0.32, -0.27), (0.45, -0.17), (0.45, -0.14), (0.32, -0.235)
    ], UV_FLOOR)
    # Side rocker rubber rub-rails along the step-in entry
    m.add_box(-0.30, -0.285, -0.18, -0.265, -0.225, 0.25, UV_BUMPER)
    m.add_box(0.265, -0.285, -0.18, 0.30, -0.225, 0.25, UV_BUMPER)
    # Accelerator & brake pedals on driver side (+X)
    m.add_box(0.06, -0.22, 0.31, 0.11, -0.16, 0.35, UV_METAL_CHR)
    m.add_box(0.16, -0.23, 0.30, 0.21, -0.15, 0.34, UV_METAL_CHR)

    # 4. Sculpted Front Cowl / Nose (Z = +0.25 .. +0.605)
    # Main central cowl body (strictly convex tapered classic golf cart hood!)
    m.add_prism_x(-0.19, 0.19, [
        (0.27, -0.24),
        (0.585, -0.24),
        (0.605, -0.12),
        (0.575, -0.04),
        (0.32, 0.015),
        (0.26, 0.00),
    ], UV_BODY_HEAD, uv_caps=UV_BODY_HEAD, uv_top=UV_BODY_HEAD_TOP, uv_front=UV_BODY_HEAD)

    # Outer front fender shoulders built from strictly convex sub-prisms around the front wheel arch!
    for sign in (-1.0, 1.0):
        xa, xb = (0.185, 0.298) if sign > 0 else (-0.298, -0.185)
        # Upper sloped fender deck above wheel arch (Z = +0.25 .. +0.575)
        m.add_prism_x(xa, xb, [
            (0.25, -0.105),
            (0.54, -0.105),
            (0.575, -0.045),
            (0.32, 0.012),
            (0.25, 0.00),
        ], UV_BODY_HEAD, uv_caps=UV_BODY_MID, uv_top=UV_BODY_HEAD_TOP, uv_front=UV_BODY_HEAD)
        # Front nose cheek ahead of front wheel (Z = +0.53 .. +0.605)
        m.add_prism_x(xa, xb, [
            (0.535, -0.215),
            (0.595, -0.215),
            (0.605, -0.12),
            (0.575, -0.045),
            (0.535, -0.105),
        ], UV_BODY_HEAD, uv_caps=UV_BODY_MID, uv_top=UV_BODY_HEAD_TOP, uv_front=UV_BODY_HEAD)
        # Clean black rubber wheel-arch trim bars framing the front wheel
        fx0 = 0.286 if sign > 0 else -0.306
        fx1 = 0.306 if sign > 0 else -0.286
        m.add_box(fx0, -0.118, 0.31, fx1, -0.095, 0.49, UV_BUMPER)
        m.add_prism_x(fx0, fx1, [(0.485, -0.115), (0.545, -0.175), (0.545, -0.155), (0.49, -0.095)], UV_BUMPER)
        m.add_prism_x(fx0, fx1, [(0.265, -0.165), (0.315, -0.115), (0.315, -0.095), (0.265, -0.145)], UV_BUMPER)

    # Front nose recessed dark louvered grille
    m.add_box(-0.13, -0.205, 0.592, 0.13, -0.105, 0.612, UV_GRILLE)
    # Front chrome emblem bar above grille
    m.add_box(-0.07, -0.095, 0.590, 0.07, -0.072, 0.608, UV_METAL_CHR)

    # Dual inset Headlights (Left = +X, Right = -X)
    # Left Headlight (Mask: Lights L H)
    m.add_box(0.165, -0.185, 0.592, 0.265, -0.115, 0.614, UV_METAL_DARK, uv_front=UV_HEADLIGHT_L)
    # Right Headlight (Mask: Lights R H)
    m.add_box(-0.265, -0.185, 0.592, -0.165, -0.115, 0.614, UV_METAL_DARK, uv_front=UV_HEADLIGHT_R)

    # 5. Dashboard Pod, Steering Column & 3D Steering Wheel
    m.add_prism_x(-0.28, 0.28, [
        (0.22, -0.06),
        (0.32, -0.06),
        (0.33, 0.02),
        (0.23, 0.025),
    ], UV_DASH, uv_top=UV_DASH, uv_back=UV_DASH)
    # Steering column (driver side +X = +0.145)
    m.add_tube((0.145, -0.24, 0.34), (0.145, 0.220, 0.152), 0.017, UV_METAL_DARK, sides=8, cap_end=True)
    # Steering wheel hub + torus + 3 spokes
    sw_center = (0.145, 0.230, 0.140)
    sw_axis = v_norm((0.0, 0.52, -0.85))  # tilted cleanly toward driver!
    m.add_torus(sw_center, sw_axis, 0.082, 0.013, UV_METAL_DARK, seg_major=14, seg_minor=6)
    # Center hub cap
    m.add_tube(v_add(sw_center, v_scale(sw_axis, -0.012)), v_add(sw_center, v_scale(sw_axis, 0.014)),
               0.024, UV_BUMPER, sides=8, cap_start=True, cap_end=True)
    # 3 spokes inside steering wheel
    ref = (1.0, 0.0, 0.0)
    sw_u = v_norm(v_cross(sw_axis, ref))
    sw_v = v_norm(v_cross(sw_axis, sw_u))
    for ang_deg in (90, 210, 330):
        ang = math.radians(ang_deg)
        spoke_dir = v_add(v_scale(sw_u, math.cos(ang)), v_scale(sw_v, math.sin(ang)))
        m.add_tube(sw_center, v_add(sw_center, v_scale(spoke_dir, 0.078)), 0.008, UV_METAL_CHR, sides=6)

    # 6. Rear Fiberglass Body Tub (strictly convex sub-blocks around rear wheel wells!)
    # Central battery tub between rear wheels (X = -0.19 .. +0.19)
    m.add_box(-0.19, -0.27, -0.595, 0.19, -0.075, 0.02, UV_BODY_TAIL,
              uv_top=UV_BODY_TAIL_TOP, uv_left=UV_BODY_MID, uv_right=UV_BODY_MID, uv_back=UV_BODY_TAIL)
    # Outer rear quarter panels (convex 3-part assembly per side: front riser, arch bridge, rear tail cheek)
    for sign in (-1.0, 1.0):
        xa, xb = (0.185, 0.298) if sign > 0 else (-0.298, -0.185)
        # Part A: Front seat-box flank ahead of rear wheel (Z = -0.255 .. +0.02)
        m.add_box(xa, -0.25, -0.255, xb, -0.075, 0.02, UV_BODY_MID,
                  uv_top=UV_BODY_MID_TOP, uv_front=UV_BODY_MID_TOP)
        # Part B: Upper fender bridge above rear wheel arch (Z = -0.52 .. -0.255)
        m.add_box(xa, -0.112, -0.52, xb, -0.075, -0.255, UV_BODY_MID,
                  uv_top=UV_BODY_TAIL_TOP)
        # Part C: Rear corner cheek behind rear wheel (Z = -0.595 .. -0.52)
        m.add_box(xa, -0.22, -0.595, xb, -0.075, -0.52, UV_BODY_TAIL,
                  uv_top=UV_BODY_TAIL_TOP, uv_left=UV_BODY_MID, uv_right=UV_BODY_MID, uv_back=UV_BODY_TAIL)
        # Clean black rubber wheel-arch trim bars framing the rear wheel
        fx0 = 0.286 if sign > 0 else -0.306
        fx1 = 0.306 if sign > 0 else -0.286
        m.add_box(fx0, -0.120, -0.49, fx1, -0.098, -0.29, UV_BUMPER)
        m.add_prism_x(fx0, fx1, [(-0.29, -0.120), (-0.25, -0.170), (-0.25, -0.148), (-0.29, -0.098)], UV_BUMPER)
        m.add_prism_x(fx0, fx1, [(-0.53, -0.170), (-0.49, -0.120), (-0.49, -0.098), (-0.53, -0.148)], UV_BUMPER)

    # Electric Charging Port bezel on Front-Left Cowl Nose (under/by hood, not where a gas cap sits)
    m.add_box(0.286, -0.185, 0.535, 0.304, -0.115, 0.590, UV_METAL_DARK, uv_left=UV_CHARGE_PORT)

    # Dual Rear Taillights / Brake Lights (Left = +X, Right = -X)
    m.add_box(0.175, -0.190, -0.608, 0.270, -0.125, -0.588, UV_METAL_DARK, uv_back=UV_TAILLIGHT_L)
    m.add_box(-0.270, -0.190, -0.608, -0.175, -0.125, -0.588, UV_METAL_DARK, uv_back=UV_TAILLIGHT_R)

    # 7. Plush 2-Seater Vinyl Bench Seat, Backrest & Side Hip Restraints
    # Lower bench cushion (sleeker beveled top so thighs rest cleanly on top)
    m.add_prism_x(-0.275, 0.275, [
        (-0.22, -0.075),
        (0.030, -0.075),
        (0.040, -0.054),
        (0.025, -0.045),
        (-0.21, -0.045),
        (-0.23, -0.058),
    ], UV_SEAT, uv_caps=UV_SEAT, uv_top=UV_SEAT)
    # Backrest cushion (reclined ~10 deg, floating cleanly on 2 black posts)
    m.add_prism_x(-0.265, 0.265, [
        (-0.255, 0.020),
        (-0.205, 0.015),
        (-0.235, 0.205),
        (-0.285, 0.205),
    ], UV_SEAT, uv_caps=UV_SEAT, uv_front=UV_SEAT, uv_back=UV_BUMPER)
    # 2 backrest steel mounting posts
    for px in (-0.15, 0.15):
        m.add_tube((px, -0.075, -0.22), (px, 0.055, -0.24), 0.014, UV_METAL_DARK, sides=6)
    # Curved tubular black hip-restraint armrests on Left (+X) & Right (-X)
    for sign in (-1.0, 1.0):
        ax = sign * 0.282
        m.add_tube((ax, -0.07, 0.01), (ax, 0.060, -0.01), 0.012, UV_METAL_DARK, sides=6)
        m.add_tube((ax, 0.060, -0.01), (ax, 0.070, -0.18), 0.012, UV_METAL_DARK, sides=6)
        m.add_tube((ax, 0.070, -0.18), (ax, -0.07, -0.20), 0.012, UV_METAL_DARK, sides=6)

    # 8. Rear Utility Cargo Rack & Golf-Bag Well (Z = -0.59 .. -0.26)
    # Dark slatted cargo bed surface
    m.add_box(-0.265, -0.080, -0.585, 0.265, -0.058, -0.265, UV_FLOOR)
    # Raised perimeter tubular cargo rack rails (makes TruckBed cargo utility obvious!)
    rail_y = 0.065
    # 4 corner stanchions
    for rx in (-0.26, 0.26):
        for rz in (-0.57, -0.28):
            m.add_tube((rx, -0.065, rz), (rx, rail_y, rz), 0.011, UV_METAL_DARK, sides=6)
    # Left, right, rear, and front top rails
    m.add_tube((0.26, rail_y, -0.28), (0.26, rail_y, -0.57), 0.012, UV_METAL_DARK, sides=6)
    m.add_tube((-0.26, rail_y, -0.28), (-0.26, rail_y, -0.57), 0.012, UV_METAL_DARK, sides=6)
    m.add_tube((-0.26, rail_y, -0.57), (0.26, rail_y, -0.57), 0.012, UV_METAL_DARK, sides=6)
    # Mid-height horizontal tie-down bars on sides and back
    mid_y = 0.005
    m.add_tube((0.26, mid_y, -0.28), (0.26, mid_y, -0.57), 0.009, UV_METAL_DARK, sides=6)
    m.add_tube((-0.26, mid_y, -0.28), (-0.26, mid_y, -0.57), 0.009, UV_METAL_DARK, sides=6)
    m.add_tube((-0.26, mid_y, -0.57), (0.26, mid_y, -0.57), 0.009, UV_METAL_DARK, sides=6)
    # Golf-bag retaining bar behind backrest (classic country club detail!)
    m.add_tube((-0.22, 0.14, -0.32), (0.22, 0.14, -0.32), 0.011, UV_METAL_CHR, sides=6)
    m.add_tube((-0.22, 0.065, -0.32), (-0.22, 0.14, -0.32), 0.010, UV_METAL_DARK, sides=6)
    m.add_tube((0.22, 0.065, -0.32), (0.22, 0.14, -0.32), 0.010, UV_METAL_DARK, sides=6)

    # 9. Split Folding Polycarbonate Front Windshield (raked back cleanly along front struts)
    # Front struts go from (x=±0.265, y=-0.01, z=0.315) to (x=±0.265, y=0.526, z=0.145)
    # Windshield pane spans X in [-0.252, +0.252], Y from 0.022 to 0.514
    w_bot_y, w_bot_z = 0.022, 0.302
    w_mid_y, w_mid_z = 0.268, 0.225
    w_top_y, w_top_z = 0.514, 0.148
    # Lower & upper glass panes (double-sided so visible from front & behind!)
    m.add_quad((-0.252, w_bot_y, w_bot_z), (0.252, w_bot_y, w_bot_z),
               (0.252, w_mid_y - 0.006, w_mid_z + 0.002), (-0.252, w_mid_y - 0.006, w_mid_z + 0.002),
               UV_GLASS, double_sided=True)
    m.add_quad((-0.252, w_mid_y + 0.006, w_mid_z - 0.002), (0.252, w_mid_y + 0.006, w_mid_z - 0.002),
               (0.252, w_top_y, w_top_z), (-0.252, w_top_y, w_top_z),
               UV_GLASS, double_sided=True)
    # Horizontal black folding hinge strip across middle of windshield + top/bottom seal strips
    m.add_tube((-0.260, w_mid_y, w_mid_z), (0.260, w_mid_y, w_mid_z), 0.008, UV_BUMPER, sides=6)
    m.add_tube((-0.260, w_top_y, w_top_z), (0.260, w_top_y, w_top_z), 0.008, UV_BUMPER, sides=6)
    m.add_tube((-0.260, w_bot_y, w_bot_z), (0.260, w_bot_y, w_bot_z), 0.009, UV_BUMPER, sides=6)

    # 10. Roof Canopy & 4 Slender Open-Air Struts (THE unmistakable golf-cart silhouette!)
    # 2 angled front roof struts
    for sign in (-1.0, 1.0):
        sx = sign * 0.265
        m.add_tube((sx, -0.01, 0.315), (sx, 0.526, 0.145), 0.013, UV_METAL_DARK, sides=8)
        # 2 vertical rear roof struts rising from rear body to rear canopy edge
        m.add_tube((sx, -0.075, -0.525), (sx, 0.526, -0.505), 0.014, UV_METAL_DARK, sides=8)
        # Longitudinal under-roof support rails
        m.add_tube((sx, 0.520, 0.165), (sx, 0.520, -0.52), 0.012, UV_METAL_DARK, sides=6)
    # Crossbars under canopy
    m.add_tube((-0.265, 0.520, 0.145), (0.265, 0.520, 0.145), 0.011, UV_METAL_DARK, sides=6)
    m.add_tube((-0.265, 0.520, -0.505), (0.265, 0.520, -0.505), 0.011, UV_METAL_DARK, sides=6)

    # Domed ABS Sun Canopy Roof (X in [-0.305, +0.305], Z in [-0.575, +0.265], Y in [0.520, 0.570])
    m.add_prism_x(-0.305, 0.305, [
        (-0.575, 0.520),
        (0.265, 0.520),
        (0.275, 0.540),
        (0.235, 0.560),
        (-0.15, 0.570),
        (-0.545, 0.562),
        (-0.580, 0.540),
    ], UV_ROOF, uv_caps=UV_ROOF, uv_top=UV_ROOF, uv_front=UV_ROOF, uv_back=UV_ROOF)
    # Side canopy overhang trim lip (gives crisp bevel profile!)
    for sign in (-1.0, 1.0):
        xa, xb = (0.295, 0.312) if sign > 0 else (-0.312, -0.295)
        m.add_box(xa, 0.514, -0.575, xb, 0.542, 0.268, UV_ROOF)

    return m


# ---------------------------------------------------------------------------
# Cargo Filler Textures & 3D Meshes (Stages 1-3 for Rear Utility Cargo Rack)
# Exact 1:1 coordinate space of Vehicles_GolfCart.fbx:
#   Inside rear rack: X in [-0.242, +0.242], Z in [-0.555, -0.290]
#   Floor top: Y = -0.058, Roof underside: Y = 0.520
# ---------------------------------------------------------------------------
UV_CARGO_BOX     = (0.02, 0.02, 0.32, 0.48)  # Kraft cardboard supply box
UV_CARGO_CRATE   = (0.34, 0.02, 0.65, 0.48)  # Slatted wooden supply crate
UV_CARGO_DUFFEL  = (0.67, 0.02, 0.98, 0.48)  # Olive-drab duffel bag
UV_CARGO_PACK    = (0.02, 0.52, 0.32, 0.98)  # Khaki/tan canvas supply sack
UV_CARGO_TOOLBOX = (0.34, 0.52, 0.65, 0.98)  # Red metal toolbox / cooler
UV_CARGO_TARP    = (0.67, 0.52, 0.98, 0.98)  # Rolled dark teal/green tarp


def generate_cargo_texture(out_path):
    """512x512 generic cargo atlas (boxes, crate, duffel, pack, toolbox, tarp)."""
    c = Canvas(512, 512, bg=(42, 42, 44, 255))

    # 1. Cardboard supply box
    u0, v0, u1, v1 = UV_CARGO_BOX
    c.fill_grad_uv(u0, v0, u1, v1, (194, 158, 108, 255), (156, 122, 76, 255))
    # Packing tape strip & fold seam
    mid_u = (u0 + u1) * 0.5
    c.fill_rect_uv(mid_u - 0.025, v0, mid_u + 0.025, v1, (214, 188, 138, 255))
    c.fill_rect_uv(mid_u - 0.002, v0, mid_u + 0.002, v1, (118, 90, 54, 255))
    # Shipping label
    c.fill_rect_uv(u0 + 0.03, v0 + 0.06, u0 + 0.11, v0 + 0.16, (238, 234, 222, 255))
    c.fill_rect_uv(u0 + 0.04, v0 + 0.08, u0 + 0.10, v0 + 0.095, (72, 68, 62, 255))
    c.fill_rect_uv(u0 + 0.04, v0 + 0.11, u0 + 0.09, v0 + 0.12, (112, 106, 98, 255))
    c.stroke_rect_uv(u0, v0, u1, v1, 3, (112, 84, 48, 255))

    # 2. Wooden supply crate
    u0, v0, u1, v1 = UV_CARGO_CRATE
    c.fill_grad_uv(u0, v0, u1, v1, (176, 134, 84, 255), (132, 96, 56, 255))
    for i in range(1, 5):
        sv = v0 + i * ((v1 - v0) / 5.0)
        c.fill_rect_uv(u0 + 0.02, sv - 0.005, u1 - 0.02, sv + 0.005, (86, 62, 36, 255))
    # Diagonal brace hint + framing border
    c.stroke_rect_uv(u0, v0, u1, v1, 8, (104, 74, 42, 255))
    c.stroke_rect_uv(u0 + 0.016, v0 + 0.016, u1 - 0.016, v1 - 0.016, 2, (74, 52, 28, 255))

    # 3. Olive-drab duffel bag
    u0, v0, u1, v1 = UV_CARGO_DUFFEL
    c.fill_grad_uv(u0, v0, u1, v1, (98, 112, 74, 255), (66, 78, 48, 255))
    # Fabric grain stripes
    for i in range(10):
        gv = v0 + 0.02 + i * 0.044
        c.fill_rect_uv(u0 + 0.01, gv, u1 - 0.01, gv + 0.006, (82, 94, 62, 255))
    # Black webbing straps & zipper seam
    c.fill_rect_uv(u0 + 0.06, v0, u0 + 0.09, v1, (36, 38, 34, 255))
    c.fill_rect_uv(u1 - 0.09, v0, u1 - 0.06, v1, (36, 38, 34, 255))
    c.fill_rect_uv(u0, (v0 + v1) * 0.5 - 0.008, u1, (v0 + v1) * 0.5 + 0.008, (48, 46, 40, 255))
    c.stroke_rect_uv(u0, v0, u1, v1, 3, (44, 52, 32, 255))

    # 4. Khaki/tan canvas supply sack / pack
    u0, v0, u1, v1 = UV_CARGO_PACK
    c.fill_grad_uv(u0, v0, u1, v1, (186, 170, 132, 255), (144, 128, 94, 255))
    c.fill_rect_uv(u0 + 0.04, v0 + 0.14, u1 - 0.04, v0 + 0.18, (88, 74, 52, 255))
    c.fill_rect_uv(u0 + 0.09, v0 + 0.16, u0 + 0.13, v0 + 0.30, (78, 64, 46, 255))
    c.fill_rect_uv(u1 - 0.13, v0 + 0.16, u1 - 0.09, v0 + 0.30, (78, 64, 46, 255))
    c.stroke_rect_uv(u0, v0, u1, v1, 3, (104, 92, 66, 255))

    # 5. Red metal toolbox / cooler
    u0, v0, u1, v1 = UV_CARGO_TOOLBOX
    c.fill_grad_uv(u0, v0, u1, v1, (176, 48, 42, 255), (126, 28, 26, 255))
    # Dark lid trim line & silver latches
    lid_v = v0 + 0.14
    c.fill_rect_uv(u0, lid_v - 0.012, u1, lid_v + 0.012, (46, 42, 42, 255))
    c.fill_rect_uv(u0 + 0.06, lid_v - 0.025, u0 + 0.10, lid_v + 0.030, (208, 214, 220, 255))
    c.fill_rect_uv(u1 - 0.10, lid_v - 0.025, u1 - 0.06, lid_v + 0.030, (208, 214, 220, 255))
    c.stroke_rect_uv(u0, v0, u1, v1, 3, (78, 18, 18, 255))

    # 6. Rolled canvas tarp / sleeping pad
    u0, v0, u1, v1 = UV_CARGO_TARP
    c.fill_grad_uv(u0, v0, u1, v1, (72, 108, 98, 255), (46, 72, 64, 255))
    for i in range(12):
        rv = v0 + 0.015 + i * 0.036
        c.fill_rect_uv(u0 + 0.01, rv, u1 - 0.01, rv + 0.008, (54, 84, 76, 255))
    # Dark tie straps
    c.fill_rect_uv(u0 + 0.06, v0, u0 + 0.088, v1, (34, 34, 36, 255))
    c.fill_rect_uv(u1 - 0.088, v0, u1 - 0.06, v1, (34, 34, 36, 255))
    c.stroke_rect_uv(u0, v0, u1, v1, 3, (32, 48, 44, 255))

    c.save(out_path)


def build_golfcart_cargo(stage):
    """Build generic supply cargo filler mesh for stage 1 (light), 2 (half), or 3 (full)."""
    m = PZMesh(f"Vehicles_GolfCart_Cargo{stage}")
    fy = -0.058  # exact top surface of rear cargo bed floor

    if stage == 1:
        # Light load (~1-35%): one cardboard box, compact olive duffel, small red toolbox
        m.add_box(-0.220, fy, -0.530, -0.020, 0.060, -0.350, UV_CARGO_BOX)
        m.add_box(0.010, fy, -0.490, 0.220, 0.035, -0.330, UV_CARGO_DUFFEL)
        m.add_box(0.030, fy, -0.550, 0.210, 0.015, -0.495, UV_CARGO_TOOLBOX)

    elif stage == 2:
        # Half full (~36-70%): fills across rack up to/above the Y=0.065 rails
        m.add_box(-0.235, fy, -0.545, -0.015, 0.082, -0.390, UV_CARGO_CRATE)
        m.add_box(-0.225, fy, -0.382, -0.025, 0.050, -0.295, UV_CARGO_DUFFEL)
        m.add_box(0.005, fy, -0.545, 0.232, 0.056, -0.390, UV_CARGO_BOX)
        m.add_box(0.020, 0.056, -0.530, 0.210, 0.115, -0.405, UV_CARGO_PACK)
        m.add_box(0.015, fy, -0.385, 0.225, 0.048, -0.295, UV_CARGO_TOOLBOX)

    elif stage == 3:
        # Full load (~71-100%): packed base + stacked boxes/crate/pack + rolled tarp on top (Y <= 0.255)
        # Lower layer filling entire rack
        m.add_box(-0.238, fy, -0.550, -0.012, 0.088, -0.395, UV_CARGO_CRATE)
        m.add_box(-0.235, fy, -0.390, -0.010, 0.078, -0.292, UV_CARGO_DUFFEL)
        m.add_box(0.000, fy, -0.550, 0.238, 0.072, -0.395, UV_CARGO_BOX)
        m.add_box(0.005, fy, -0.390, 0.235, 0.068, -0.292, UV_CARGO_TOOLBOX)
        # Upper stacked layer
        m.add_box(-0.225, 0.088, -0.538, -0.020, 0.195, -0.385, UV_CARGO_BOX)
        m.add_box(-0.215, 0.078, -0.380, -0.005, 0.172, -0.300, UV_CARGO_PACK)
        m.add_box(-0.005, 0.072, -0.540, 0.225, 0.180, -0.395, UV_CARGO_CRATE)
        m.add_box(0.010, 0.068, -0.388, 0.215, 0.165, -0.300, UV_CARGO_DUFFEL)
        # Cylindrical rolled tarp/sleeping pad strapped neatly across top (peaks around Y=0.250)
        m.add_tube((-0.205, 0.218, -0.455), (0.205, 0.218, -0.455), 0.036, UV_CARGO_TARP, sides=10, cap_start=True, cap_end=True)

    return m


# ---------------------------------------------------------------------------
# Build Custom Compact Golf Cart Wheel Mesh
# Matches vanilla Vehicles_Wheel.txt axis convention:
#   X = axle width [-0.062, +0.062]
#   Y, Z = circular tire cross-section, radius = 0.125 (matches wheel.radius = 0.120)
# ---------------------------------------------------------------------------

def build_golfcart_wheel():
    m = PZMesh("Vehicles_GolfCart_Wheel")
    r_outer = 0.125
    r_shoulder = 0.118
    r_rim = 0.072
    hw = 0.060      # full tire half-width
    hw_tread = 0.050
    sides = 16

    # Tire tread cylinder (X from -hw_tread to +hw_tread) mapped to left half of wheel texture (u: 0.02..0.44)
    for i in range(sides):
        a0 = 2.0 * math.pi * i / sides
        a1 = 2.0 * math.pi * (i + 1) / sides
        y0, z0 = r_outer * math.cos(a0), r_outer * math.sin(a0)
        y1, z1 = r_outer * math.cos(a1), r_outer * math.sin(a1)
        n0 = (0.0, math.cos(a0), math.sin(a0))
        n1 = (0.0, math.cos(a1), math.sin(a1))
        tv0 = i / sides
        tv1 = (i + 1) / sides
        # Tread band
        p00 = (-hw_tread, y0, z0)
        p10 = (hw_tread, y0, z0)
        p11 = (hw_tread, y1, z1)
        p01 = (-hw_tread, y1, z1)
        m.add_tri(p00, p10, p11, (0.04, tv0), (0.42, tv0), (0.42, tv1), n0, n0, n1)
        m.add_tri(p00, p11, p01, (0.04, tv0), (0.42, tv1), (0.04, tv1), n0, n1, n1)

        # Rounded shoulders into sidewall on both +X and -X
        sy0, sz0 = r_shoulder * math.cos(a0), r_shoulder * math.sin(a0)
        sy1, sz1 = r_shoulder * math.cos(a1), r_shoulder * math.sin(a1)
        # +X shoulder
        ns0 = v_norm((0.55, math.cos(a0), math.sin(a0)))
        ns1 = v_norm((0.55, math.cos(a1), math.sin(a1)))
        m.add_tri((hw_tread, y0, z0), (hw, sy0, sz0), (hw, sy1, sz1),
                  (0.42, tv0), (0.46, tv0), (0.46, tv1), ns0, ns0, ns1)
        m.add_tri((hw_tread, y0, z0), (hw, sy1, sz1), (hw_tread, y1, z1),
                  (0.42, tv0), (0.46, tv1), (0.42, tv1), ns0, ns1, ns1)
        # -X shoulder
        ns0n = v_norm((-0.55, math.cos(a0), math.sin(a0)))
        ns1n = v_norm((-0.55, math.cos(a1), math.sin(a1)))
        m.add_tri((-hw, sy0, sz0), (-hw_tread, y0, z0), (-hw_tread, y1, z1),
                  (0.02, tv0), (0.04, tv0), (0.04, tv1), ns0n, ns0n, ns1n)
        m.add_tri((-hw, sy0, sz0), (-hw_tread, y1, z1), (-hw, sy1, sz1),
                  (0.02, tv0), (0.04, tv1), (0.02, tv1), ns0n, ns1n, ns1n)

    # Both circular sidewalls + rims mapped to right half of wheel texture:
    # Center of wheel face in UV = (0.75, 0.50), radius in UV = 0.23
    uc, vc, ur = 0.75, 0.50, 0.23
    for sign in (1.0, -1.0):
        x_face = sign * hw
        x_hub = sign * (hw - 0.008)  # subtle recessed wheel dish!
        n_face = (sign, 0.0, 0.0)
        for i in range(sides):
            a0 = 2.0 * math.pi * i / sides
            a1 = 2.0 * math.pi * (i + 1) / sides
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            # Outer sidewall ring (r_shoulder -> r_rim)
            po0 = (x_face, r_shoulder * c0, r_shoulder * s0)
            po1 = (x_face, r_shoulder * c1, r_shoulder * s1)
            pi0 = (x_face, r_rim * c0, r_rim * s0)
            pi1 = (x_face, r_rim * c1, r_rim * s1)
            uo0 = (uc + ur * s0, vc - ur * c0)
            uo1 = (uc + ur * s1, vc - ur * c1)
            rr = ur * (r_rim / r_shoulder)
            ui0 = (uc + rr * s0, vc - rr * c0)
            ui1 = (uc + rr * s1, vc - rr * c1)
            m.add_tri(po0, po1, pi1, uo0, uo1, ui1, n_face, n_face, n_face)
            m.add_tri(po0, pi1, pi0, uo0, ui1, ui0, n_face, n_face, n_face)
            # Inner rim + hubcap fan (slightly dished to x_hub)
            ph = (x_hub, 0.0, 0.0)
            m.add_tri(ph, pi0, pi1, (uc, vc), ui0, ui1, n_face, n_face, n_face)

    return m


# ---------------------------------------------------------------------------
# Texture Generators (512x512 Shell skins, Mask, Lights + 256x256 Wheel)
# ---------------------------------------------------------------------------

SKINS = {
    "white": {
        "body_top": (242, 242, 236, 255),
        "body_bot": (212, 214, 206, 255),
        "stripe":   (28, 92, 54, 255),      # Country Club Forest Green stripe
        "pinstripe": (198, 166, 72, 255),   # Gold accent
        "roof_top": (248, 246, 238, 255),
        "roof_bot": (222, 220, 210, 255),
        "seat_top": (208, 184, 146, 255),   # Warm tan vinyl
        "seat_bot": (172, 148, 112, 255),
        "seat_seam": (132, 110, 82, 255),
    },
    "green": {
        "body_top": (34, 96, 58, 255),      # Classic Hunter Green
        "body_bot": (22, 66, 38, 255),
        "stripe":   (218, 188, 96, 255),    # Gold stripe
        "pinstripe": (244, 240, 224, 255),
        "roof_top": (242, 238, 224, 255),   # Cream canopy
        "roof_bot": (214, 208, 192, 255),
        "seat_top": (216, 192, 152, 255),   # Tan vinyl
        "seat_bot": (180, 156, 118, 255),
        "seat_seam": (138, 116, 86, 255),
    },
    "cream": {
        "body_top": (236, 222, 192, 255),   # Resort Cream / Champagne
        "body_bot": (204, 188, 158, 255),
        "stripe":   (126, 34, 42, 255),     # Burgundy stripe
        "pinstripe": (212, 184, 112, 255),
        "roof_top": (246, 242, 232, 255),
        "roof_bot": (220, 214, 200, 255),
        "seat_top": (152, 98, 64, 255),     # Saddle brown vinyl
        "seat_bot": (118, 72, 46, 255),
        "seat_seam": (84, 48, 30, 255),
    },
    "blue": {
        "body_top": (46, 84, 134, 255),     # Marina / Country Club Blue
        "body_bot": (30, 56, 94, 255),
        "stripe":   (236, 240, 244, 255),   # Crisp white stripe
        "pinstripe": (160, 196, 228, 255),
        "roof_top": (246, 248, 250, 255),
        "roof_bot": (218, 222, 228, 255),
        "seat_top": (196, 200, 204, 255),   # Cool light-grey vinyl
        "seat_bot": (156, 162, 168, 255),
        "seat_seam": (118, 124, 130, 255),
    },
}


def generate_shell_texture(skin_cfg, out_path):
    c = Canvas(512, 512, bg=(40, 42, 44, 255))

    # --- 1. Body Paint Tiles (Solid Top halves + Striped Side/Front/Rear halves) ---
    seam = tuple(max(0, int(skin_cfg["body_bot"][k] * 0.78)) for k in range(3)) + (255,)
    for top_rect, side_rect in (
        (UV_BODY_HEAD_TOP, UV_BODY_HEAD),
        (UV_BODY_MID_TOP, UV_BODY_MID),
        (UV_BODY_TAIL_TOP, UV_BODY_TAIL),
    ):
        # Clean glossy painted top surfaces (hood & deck — no stripe)
        u0, v0, u1, v1 = top_rect
        c.fill_grad_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, skin_cfg["body_top"], skin_cfg["body_top"])
        c.stroke_rect_uv(u0, v0, u1, v1, 2, seam)
        # Side/Front/Rear painted panels with crisp Country Club stripe + gold pinstripe
        u0, v0, u1, v1 = side_rect
        c.fill_grad_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, skin_cfg["body_top"], skin_cfg["body_bot"])
        c.fill_rect_uv(u0 - 0.01, v0 + 0.045, u1 + 0.01, v0 + 0.078, skin_cfg["stripe"])
        c.fill_rect_uv(u0 - 0.01, v0 + 0.036, u1 + 0.01, v0 + 0.044, skin_cfg["pinstripe"])
        c.stroke_rect_uv(u0, v0, u1, v1, 2, seam)

    # --- 2. Roof Canopy Tile ---
    u0, v0, u1, v1 = UV_ROOF
    c.fill_grad_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, skin_cfg["roof_top"], skin_cfg["roof_bot"])
    # Molded structural ribs on roof canopy
    rib_col = tuple(max(0, int(skin_cfg["roof_bot"][k] * 0.90)) for k in range(3)) + (255,)
    for i in range(4):
        rv = v0 + 0.055 + i * 0.06
        c.fill_rect_uv(u0 + 0.04, rv, u1 - 0.04, rv + 0.012, rib_col)
    c.stroke_rect_uv(u0, v0, u1, v1, 3, rib_col)

    # --- 3. Vinyl Bench Seat Tile ---
    u0, v0, u1, v1 = UV_SEAT
    c.fill_grad_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, skin_cfg["seat_top"], skin_cfg["seat_bot"])
    # Vertical pleated upholstery stitch lines
    for i in range(1, 8):
        su = u0 + i * ((u1 - u0) / 8.0)
        c.fill_rect_uv(su - 0.003, v0 + 0.02, su + 0.003, v1 - 0.02, skin_cfg["seat_seam"])
    c.stroke_rect_uv(u0, v0, u1, v1, 3, skin_cfg["seat_seam"])

    # --- 4. Polycarbonate Windshield Glass Tile ---
    u0, v0, u1, v1 = UV_GLASS
    c.fill_grad_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, (176, 206, 224, 255), (128, 162, 186, 255))
    # Subtle diagonal specular highlight streak across windshield
    x0, y0 = int(u0 * 512), int(v0 * 512)
    x1, y1 = int(u1 * 512), int(v1 * 512)
    for y in range(y0, y1):
        for x in range(x0, x1):
            d = (x - x0) - (y - y0)
            if 18 <= d <= 34 or 42 <= d <= 48:
                c.blend_px(x, y, (235, 246, 255, 95))
    c.stroke_rect_uv(u0, v0, u1, v1, 4, (32, 34, 38, 255))

    # --- 5. Dashboard & Battery Charge Gauge ---
    u0, v0, u1, v1 = UV_DASH
    c.fill_grad_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, (56, 58, 62, 255), (38, 40, 44, 255))
    # Battery state-of-charge gauge bar (Red -> Yellow -> Green!)
    c.fill_rect_uv(u0 + 0.03, v0 + 0.03, u0 + 0.12, v0 + 0.075, (20, 22, 24, 255))
    c.fill_rect_uv(u0 + 0.036, v0 + 0.042, u0 + 0.056, v0 + 0.064, (200, 48, 42, 255))
    c.fill_rect_uv(u0 + 0.058, v0 + 0.042, u0 + 0.082, v0 + 0.064, (224, 186, 48, 255))
    c.fill_rect_uv(u0 + 0.084, v0 + 0.042, u0 + 0.114, v0 + 0.064, (64, 192, 86, 255))
    # Key switch silver ring
    c.fill_circle_px(int((u0 + 0.145) * 512), int((v0 + 0.055) * 512), 7, (186, 190, 196, 255))
    c.fill_circle_px(int((u0 + 0.145) * 512), int((v0 + 0.055) * 512), 3, (30, 32, 36, 255))

    # --- 6. Front Louvered Grille ---
    u0, v0, u1, v1 = UV_GRILLE
    c.fill_rect_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, (32, 34, 38, 255))
    for i in range(6):
        gy = v0 + 0.015 + i * 0.017
        c.fill_rect_uv(u0 + 0.015, gy, u1 - 0.015, gy + 0.007, (16, 18, 20, 255))
        c.fill_rect_uv(u0 + 0.015, gy + 0.007, u1 - 0.015, gy + 0.011, (64, 68, 72, 255))

    # --- 7. Ribbed Rubber Floorboard & Cargo Deck ---
    u0, v0, u1, v1 = UV_FLOOR
    c.fill_rect_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, (44, 46, 50, 255))
    for i in range(12):
        fu = u0 + i * ((u1 - u0) / 12.0)
        c.fill_rect_uv(fu, v0, fu + 0.007, v1, (30, 32, 35, 255))

    # --- 8. Matte Rubber Bumpers & Black Trim ---
    u0, v0, u1, v1 = UV_BUMPER
    c.fill_grad_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, (54, 56, 60, 255), (34, 36, 40, 255))

    # --- 9. Powder-coated Black Steel Struts / Rails / Steering ---
    u0, v0, u1, v1 = UV_METAL_DARK
    c.fill_grad_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, (62, 66, 72, 255), (32, 34, 38, 255))

    # --- 10. Chrome / Brushed Aluminum Accents ---
    u0, v0, u1, v1 = UV_METAL_CHR
    c.fill_grad_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, (222, 228, 234, 255), (146, 154, 162, 255))

    # --- 11. Electric Charge Port ---
    u0, v0, u1, v1 = UV_CHARGE_PORT
    c.fill_rect_uv(u0 - 0.005, v0 - 0.005, u1 + 0.005, v1 + 0.005, (42, 46, 50, 255))
    cx, cy = int(((u0 + u1) * 0.5) * 512), int(((v0 + v1) * 0.5) * 512)
    c.fill_circle_px(cx, cy, 18, (22, 24, 28, 255))
    c.fill_circle_px(cx, cy, 14, (58, 142, 82, 255))  # Green EV charge bezel ring
    c.fill_circle_px(cx, cy, 10, (24, 26, 30, 255))
    # 3 charging socket pins
    c.fill_circle_px(cx - 4, cy - 3, 2, (206, 210, 214, 255))
    c.fill_circle_px(cx + 4, cy - 3, 2, (206, 210, 214, 255))
    c.fill_circle_px(cx, cy + 4, 2, (206, 210, 214, 255))

    # --- 12. Headlights (unlit glass lens + chrome bezel) ---
    for rect in (UV_HEADLIGHT_L, UV_HEADLIGHT_R):
        u0, v0, u1, v1 = rect
        c.fill_rect_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, (48, 52, 56, 255))
        c.fill_grad_uv(u0 + 0.012, v0 + 0.012, u1 - 0.012, v1 - 0.012, (228, 234, 240, 255), (176, 186, 198, 255))
        # Subtle lens flutes
        for i in range(1, 6):
            lu = u0 + 0.015 + i * ((u1 - u0 - 0.03) / 6.0)
            c.fill_rect_uv(lu, v0 + 0.015, lu + 0.004, v1 - 0.015, (206, 214, 222, 255))
        c.stroke_rect_uv(u0, v0, u1, v1, 3, (170, 176, 184, 255))

    # --- 13. Taillights (unlit ruby-red lens) ---
    for rect in (UV_TAILLIGHT_L, UV_TAILLIGHT_R):
        u0, v0, u1, v1 = rect
        c.fill_rect_uv(u0 - 0.01, v0 - 0.01, u1 + 0.01, v1 + 0.01, (42, 42, 46, 255))
        c.fill_grad_uv(u0 + 0.012, v0 + 0.012, u1 - 0.012, v1 - 0.012, (186, 36, 32, 255), (124, 20, 20, 255))
        for i in range(1, 5):
            lu = u0 + 0.015 + i * ((u1 - u0 - 0.03) / 5.0)
            c.fill_rect_uv(lu, v0 + 0.015, lu + 0.005, v1 - 0.015, (148, 24, 24, 255))
        c.stroke_rect_uv(u0, v0, u1, v1, 3, (34, 34, 38, 255))

    c.save(out_path)


def generate_mask_texture(out_path):
    """Exact RGB zone colors from PZ Build 42 vehicle.frag!"""
    # Background = pure white (255,255,255) -> neutral (no zone match, never hidden)
    c = Canvas(512, 512, bg=(255, 255, 255, 255))

    # colZone1: Head (255, 0, 0)
    c.fill_rect_uv(UV_BODY_HEAD_TOP[0] - 0.01, UV_BODY_HEAD_TOP[1] - 0.01, UV_BODY_HEAD[2] + 0.01, UV_BODY_HEAD[3] + 0.01, (255, 0, 0, 255))
    # colZone2: Tail (0, 255, 0)
    c.fill_rect_uv(UV_BODY_TAIL_TOP[0] - 0.01, UV_BODY_TAIL_TOP[1] - 0.01, UV_BODY_TAIL[2] + 0.01, UV_BODY_TAIL[3] + 0.01, (0, 255, 0, 255))
    # colZone17: Roof (0, 0, 0)
    c.fill_rect_uv(UV_ROOF[0] - 0.01, UV_ROOF[1] - 0.01, UV_ROOF[2] + 0.01, UV_ROOF[3] + 0.01, (0, 0, 0, 255))
    # colZone12: Window H / Windshield (0, 128, 0) -> enables live sky reflections & windshield damage!
    c.fill_rect_uv(UV_GLASS[0] - 0.01, UV_GLASS[1] - 0.01, UV_GLASS[2] + 0.01, UV_GLASS[3] + 0.01, (0, 128, 0, 255))
    # colZone19: Lights L H (192, 0, 0)
    c.fill_rect_uv(UV_HEADLIGHT_L[0] - 0.01, UV_HEADLIGHT_L[1] - 0.01, UV_HEADLIGHT_L[2] + 0.01, UV_HEADLIGHT_L[3] + 0.01, (192, 0, 0, 255))
    # colZone18: Lights R H (64, 0, 0)
    c.fill_rect_uv(UV_HEADLIGHT_R[0] - 0.01, UV_HEADLIGHT_R[1] - 0.01, UV_HEADLIGHT_R[2] + 0.01, UV_HEADLIGHT_R[3] + 0.01, (64, 0, 0, 255))
    # colZone21: Lights L T (0, 64, 0)
    c.fill_rect_uv(UV_TAILLIGHT_L[0] - 0.01, UV_TAILLIGHT_L[1] - 0.01, UV_TAILLIGHT_L[2] + 0.01, UV_TAILLIGHT_L[3] + 0.01, (0, 64, 0, 255))
    # colZone20: Lights R T (0, 192, 0)
    c.fill_rect_uv(UV_TAILLIGHT_R[0] - 0.01, UV_TAILLIGHT_R[1] - 0.01, UV_TAILLIGHT_R[2] + 0.01, UV_TAILLIGHT_R[3] + 0.01, (0, 192, 0, 255))

    c.save(out_path)


def generate_lights_texture(out_path):
    """Emissive overlay texture for active headlights and taillights."""
    c = Canvas(512, 512, bg=(0, 0, 0, 0))

    # Bright warm-white headlight glow
    for rect in (UV_HEADLIGHT_L, UV_HEADLIGHT_R):
        u0, v0, u1, v1 = rect
        c.fill_rect_uv(u0 + 0.008, v0 + 0.008, u1 - 0.008, v1 - 0.008, (255, 248, 212, 255))
        c.fill_rect_uv(u0 + 0.028, v0 + 0.022, u1 - 0.028, v1 - 0.022, (255, 255, 245, 255))

    # Bright crimson taillight glow
    for rect in (UV_TAILLIGHT_L, UV_TAILLIGHT_R):
        u0, v0, u1, v1 = rect
        c.fill_rect_uv(u0 + 0.008, v0 + 0.008, u1 - 0.008, v1 - 0.008, (255, 42, 32, 255))
        c.fill_rect_uv(u0 + 0.028, v0 + 0.022, u1 - 0.028, v1 - 0.022, (255, 110, 72, 255))

    c.save(out_path)


def generate_wheel_texture(out_path):
    """256x256 compact golf-cart turf tire & classic white/chrome hubcap texture."""
    c = Canvas(256, 256, bg=(34, 36, 38, 255))

    # Left half: golf-turf tread pattern (u in [0.0..0.48])
    for row in range(16):
        y0 = row * 16
        for col in range(4):
            x0 = 8 + col * 28 + (6 if row % 2 else 0)
            c.fill_rect_uv(x0 / 256.0, (y0 + 2) / 256.0, (x0 + 18) / 256.0, (y0 + 11) / 256.0, (50, 52, 56, 255))

    # Right half: circular tire sidewall + off-white steel rim + chrome center hubcap
    cx, cy = 192, 128  # u=0.75, v=0.50
    c.fill_circle_px(cx, cy, 62, (46, 48, 52, 255), radial_falloff=(30, 32, 36, 255))  # Tire sidewall
    c.fill_circle_px(cx, cy, 42, (22, 24, 26, 255))                                     # Rim bead shadow
    c.fill_circle_px(cx, cy, 38, (238, 236, 226, 255), radial_falloff=(196, 194, 184, 255))  # Classic white golf-cart steel rim
    c.fill_circle_px(cx, cy, 20, (164, 168, 174, 255))                                  # Hubcap rim
    c.fill_circle_px(cx, cy, 17, (232, 236, 242, 255), radial_falloff=(148, 156, 166, 255))  # Chrome center cap
    # 4 lug nuts around hubcap
    for i in range(4):
        ang = math.radians(45 + i * 90)
        lx = int(cx + 27 * math.cos(ang))
        ly = int(cy + 27 * math.sin(ang))
        c.fill_circle_px(lx, ly, 3, (96, 100, 106, 255))

    c.save(out_path)


# ---------------------------------------------------------------------------
# Pure-Python 3D Software Rasterizer for Multi-Angle Preview Verification
# ---------------------------------------------------------------------------

def render_preview(body_mesh, wheel_mesh, body_tex_path, wheel_tex_path, out_path):
    """Render a 2x2 turntable preview sheet (Front 3/4, Rear 3/4, Side, Top Iso)."""
    def load_png_rgba(p):
        data = open(p, "rb").read()
        pos = 8
        idat = bytearray()
        w = h = 0
        while pos < len(data):
            ln = struct.unpack_from(">I", data, pos)[0]
            tag = data[pos + 4:pos + 8]
            chunk_d = data[pos + 8:pos + 8 + ln]
            pos += 12 + ln
            if tag == b"IHDR":
                w, h = struct.unpack_from(">II", chunk_d, 0)
            elif tag == b"IDAT":
                idat.extend(chunk_d)
        raw = zlib.decompress(bytes(idat))
        out = bytearray(w * h * 4)
        stride = w * 4
        for y in range(h):
            src = y * (stride + 1) + 1
            out[y * stride:(y + 1) * stride] = raw[src:src + stride]
        return w, h, out

    bw, bh, btex = load_png_rgba(body_tex_path)
    ww, wh, wtex = load_png_rgba(wheel_tex_path)

    # Wheel positions relative to mesh origin (mesh is shifted by model.offset.y = 0.39,
    # wheels are at centerOfMassOffset.y + wheel.offset.y = 0.35 - 0.33 = +0.02 -> in mesh space y = -0.37 + radius?
    # Wait: visually wheel centers sit at y = -0.27 in mesh space (bottom at -0.395, matching chassis bottom -0.36)!
    wheel_offsets = [
        (0.265, -0.265, 0.400),
        (-0.265, -0.265, 0.400),
        (0.265, -0.265, -0.390),
        (-0.265, -0.265, -0.390),
    ]

    # Collect renderable instances: (mesh, offset, tex_w, tex_h, tex_buf)
    instances = [(body_mesh, (0.0, 0.0, 0.0), bw, bh, btex)]
    for wo in wheel_offsets:
        instances.append((wheel_mesh, wo, ww, wh, wtex))

    pw, ph = 420, 360
    sheet = Canvas(pw * 2, ph * 2, bg=(38, 44, 52, 255))

    views = [
        # (yaw_deg, pitch_deg, ox, oy)
        (40, 22, 0, 0),       # Front-Left 3/4 (iconic PZ isometric angle!)
        (220, 22, pw, 0),     # Rear-Right 3/4
        (90, 8, 0, ph),       # Side profile
        (35, 52, pw, ph),     # High PZ top-down isometric!
    ]

    light_dir = v_norm((0.45, 0.80, 0.40))

    for yaw_deg, pitch_deg, ox, oy in views:
        # Subtle grass/asphalt backdrop gradient
        for y in range(ph):
            t = y / ph
            bg_c = (int(56 + 26 * t), int(76 + 34 * t), int(62 + 24 * t), 255)
            for x in range(pw):
                sheet.set_px(ox + x, oy + y, bg_c)

        zbuf = [-1e9] * (pw * ph)
        ya = math.radians(yaw_deg)
        pi = math.radians(pitch_deg)
        cy, sy = math.cos(ya), math.sin(ya)
        cp, sp = math.cos(pi), math.sin(pi)

        def proj(pt):
            x, y, z = pt
            # Yaw around Y
            x1 = x * cy - z * sy
            z1 = x * sy + z * cy
            # Pitch around X
            y2 = y * cp - z1 * sp
            z2 = y * sp + z1 * cp
            # Orthographic (like Project Zomboid!)
            scale = 225.0
            sx = pw * 0.5 + x1 * scale
            sy_p = ph * 0.54 - y2 * scale
            return sx, sy_p, z2

        def rot_n(n):
            x, y, z = n
            x1 = x * cy - z * sy
            z1 = x * sy + z * cy
            y2 = y * cp - z1 * sp
            z2 = y * sp + z1 * cp
            return (x1, y2, z2)

        for mesh, m_off, tw, th, tbuf in instances:
            for i0, i1, i2 in mesh.faces:
                p0 = v_add(mesh.verts[i0], m_off)
                p1 = v_add(mesh.verts[i1], m_off)
                p2 = v_add(mesh.verts[i2], m_off)
                s0 = proj(p0)
                s1 = proj(p1)
                s2 = proj(p2)

                # Backface cull in screen space (y-down!)
                area = (s1[0] - s0[0]) * (s2[1] - s0[1]) - (s1[1] - s0[1]) * (s2[0] - s0[0])
                if area >= 0:
                    continue

                # Flat + smooth lighting
                fn = v_norm(v_cross(v_sub(p1, p0), v_sub(p2, p0)))
                ndotl = max(0.0, v_dot(fn, light_dir))
                # Quantize lighting in 4 bands like PZ shader
                ndotl = math.floor(ndotl * 4.0) / 4.0
                shade = 0.42 + 0.58 * ndotl

                uv0, uv1, uv2 = mesh.uvs[i0], mesh.uvs[i1], mesh.uvs[i2]

                minx = max(0, int(math.floor(min(s0[0], s1[0], s2[0]))))
                maxx = min(pw - 1, int(math.ceil(max(s0[0], s1[0], s2[0]))))
                miny = max(0, int(math.floor(min(s0[1], s1[1], s2[1]))))
                maxy = min(ph - 1, int(math.ceil(max(s0[1], s1[1], s2[1]))))
                inv_a = 1.0 / area

                for py in range(miny, maxy + 1):
                    fy = py + 0.5
                    for px in range(minx, maxx + 1):
                        fx = px + 0.5
                        w0 = ((s1[0] - fx) * (s2[1] - fy) - (s1[1] - fy) * (s2[0] - fx)) * inv_a
                        w1 = ((s2[0] - fx) * (s0[1] - fy) - (s2[1] - fy) * (s0[0] - fx)) * inv_a
                        w2 = 1.0 - w0 - w1
                        if w0 >= -1e-4 and w1 >= -1e-4 and w2 >= -1e-4:
                            zz = w0 * s0[2] + w1 * s1[2] + w2 * s2[2]
                            zi = py * pw + px
                            if zz > zbuf[zi]:
                                zbuf[zi] = zz
                                u = w0 * uv0[0] + w1 * uv1[0] + w2 * uv2[0]
                                v = w0 * uv0[1] + w1 * uv1[1] + w2 * uv2[1]
                                tx = max(0, min(tw - 1, int(u * tw)))
                                ty = max(0, min(th - 1, int(v * th)))
                                ti = (ty * tw + tx) * 4
                                sheet.set_px(ox + px, oy + py, (
                                    int(tbuf[ti] * shade),
                                    int(tbuf[ti + 1] * shade),
                                    int(tbuf[ti + 2] * shade),
                                    255,
                                ))

    sheet.save(out_path)


def render_cargo_preview(body_mesh, wheel_mesh, body_tex_path, wheel_tex_path, cargo_tex_path, cargo_meshes, out_path):
    """Render a 2x2 sheet showing all 4 cargo stages (Empty, Stage 1, Stage 2, Stage 3) from rear-3/4 iso."""
    def load_png_rgba(p):
        data = open(p, "rb").read()
        pos = 8
        idat = bytearray()
        w = h = 0
        while pos < len(data):
            ln = struct.unpack_from(">I", data, pos)[0]
            tag = data[pos + 4:pos + 8]
            chunk_d = data[pos + 8:pos + 8 + ln]
            pos += 12 + ln
            if tag == b"IHDR":
                w, h = struct.unpack_from(">II", chunk_d, 0)
            elif tag == b"IDAT":
                idat.extend(chunk_d)
        raw = zlib.decompress(bytes(idat))
        out = bytearray(w * h * 4)
        stride = w * 4
        for y in range(h):
            src = y * (stride + 1) + 1
            out[y * stride:(y + 1) * stride] = raw[src:src + stride]
        return w, h, out

    bw, bh, btex = load_png_rgba(body_tex_path)
    ww, wh, wtex = load_png_rgba(wheel_tex_path)
    cw, ch, ctex = load_png_rgba(cargo_tex_path)

    wheel_offsets = [
        (0.265, -0.265, 0.400),
        (-0.265, -0.265, 0.400),
        (0.265, -0.265, -0.390),
        (-0.265, -0.265, -0.390),
    ]

    pw, ph = 420, 360
    sheet = Canvas(pw * 2, ph * 2, bg=(38, 44, 52, 255))
    light_dir = v_norm((0.35, 0.80, -0.45))

    ya = math.radians(218)
    pi = math.radians(24)
    cy, sy = math.cos(ya), math.sin(ya)
    cp, sp = math.cos(pi), math.sin(pi)

    def proj(pt):
        x, y, z = pt
        x1 = x * cy - z * sy
        z1 = x * sy + z * cy
        y2 = y * cp - z1 * sp
        z2 = y * sp + z1 * cp
        scale = 235.0
        return pw * 0.5 + x1 * scale, ph * 0.58 - y2 * scale, z2

    panels = [
        (None, 0, 0),
        (cargo_meshes[0], pw, 0),
        (cargo_meshes[1], 0, ph),
        (cargo_meshes[2], pw, ph),
    ]

    for cmesh, ox, oy in panels:
        for y in range(ph):
            t = y / ph
            bg_c = (int(56 + 24 * t), int(74 + 30 * t), int(62 + 22 * t), 255)
            for x in range(pw):
                sheet.set_px(ox + x, oy + y, bg_c)

        instances = [(body_mesh, (0.0, 0.0, 0.0), bw, bh, btex)]
        for wo in wheel_offsets:
            instances.append((wheel_mesh, wo, ww, wh, wtex))
        if cmesh is not None:
            instances.append((cmesh, (0.0, 0.0, 0.0), cw, ch, ctex))

        zbuf = [-1e9] * (pw * ph)
        for mesh, m_off, tw, th, tbuf in instances:
            for i0, i1, i2 in mesh.faces:
                p0 = v_add(mesh.verts[i0], m_off)
                p1 = v_add(mesh.verts[i1], m_off)
                p2 = v_add(mesh.verts[i2], m_off)
                s0, s1, s2 = proj(p0), proj(p1), proj(p2)
                area = (s1[0] - s0[0]) * (s2[1] - s0[1]) - (s1[1] - s0[1]) * (s2[0] - s0[0])
                if area >= 0:
                    continue
                fn = v_norm(v_cross(v_sub(p1, p0), v_sub(p2, p0)))
                ndotl = math.floor(max(0.0, v_dot(fn, light_dir)) * 4.0) / 4.0
                shade = 0.44 + 0.56 * ndotl
                uv0, uv1, uv2 = mesh.uvs[i0], mesh.uvs[i1], mesh.uvs[i2]
                minx = max(0, int(math.floor(min(s0[0], s1[0], s2[0]))))
                maxx = min(pw - 1, int(math.ceil(max(s0[0], s1[0], s2[0]))))
                miny = max(0, int(math.floor(min(s0[1], s1[1], s2[1]))))
                maxy = min(ph - 1, int(math.ceil(max(s0[1], s1[1], s2[1]))))
                inv_a = 1.0 / area
                for py in range(miny, maxy + 1):
                    fy = py + 0.5
                    for px in range(minx, maxx + 1):
                        fx = px + 0.5
                        w0 = ((s1[0] - fx) * (s2[1] - fy) - (s1[1] - fy) * (s2[0] - fx)) * inv_a
                        w1 = ((s2[0] - fx) * (s0[1] - fy) - (s2[1] - fy) * (s0[0] - fx)) * inv_a
                        w2 = 1.0 - w0 - w1
                        if w0 >= -1e-4 and w1 >= -1e-4 and w2 >= -1e-4:
                            zz = w0 * s0[2] + w1 * s1[2] + w2 * s2[2]
                            zi = py * pw + px
                            if zz > zbuf[zi]:
                                zbuf[zi] = zz
                                u = w0 * uv0[0] + w1 * uv1[0] + w2 * uv2[0]
                                v = w0 * uv0[1] + w1 * uv1[1] + w2 * uv2[1]
                                tx = max(0, min(tw - 1, int(u * tw)))
                                ty = max(0, min(th - 1, int(v * th)))
                                ti = (ty * tw + tx) * 4
                                sheet.set_px(ox + px, oy + py, (
                                    int(tbuf[ti] * shade),
                                    int(tbuf[ti + 1] * shade),
                                    int(tbuf[ti + 2] * shade),
                                    255,
                                ))

    sheet.save(out_path)


def main():
    parser = argparse.ArgumentParser(description="Build GolfCartB42 3D meshes and textures.")
    parser.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser.add_argument("--preview", default=None, help="Optional path to render 2x2 3D preview PNG.")
    parser.add_argument("--cargo-preview", default=None, help="Optional path to render 2x2 4-stage cargo preview PNG.")
    args = parser.parse_args()

    models_dir = os.path.join(args.repo, "42", "media", "models")
    models_x_dir = os.path.join(args.repo, "42", "media", "models_X", "vehicles")
    tex_dir = os.path.join(args.repo, "42", "media", "textures", "Vehicles")

    body = build_golfcart_body()
    body_fbx_path = os.path.join(models_x_dir, "Vehicles_GolfCart.fbx")
    body.write_fbx_ascii(body_fbx_path)
    xs = [v[0] for v in body.verts]
    ys = [v[1] for v in body.verts]
    zs = [v[2] for v in body.verts]
    print(f"Wrote {body_fbx_path}: {len(body.verts)} verts, {len(body.faces)} tris")
    print(f"  Body bounds: X=[{min(xs):.3f}, {max(xs):.3f}] Y=[{min(ys):.3f}, {max(ys):.3f}] Z=[{min(zs):.3f}, {max(zs):.3f}]")

    cargo_meshes = []
    for stage in (1, 2, 3):
        cm = build_golfcart_cargo(stage)
        cpath = os.path.join(models_x_dir, f"Vehicles_GolfCart_Cargo{stage}.fbx")
        cm.write_fbx_ascii(cpath)
        cargo_meshes.append(cm)
        cxs = [v[0] for v in cm.verts]
        cys = [v[1] for v in cm.verts]
        czs = [v[2] for v in cm.verts]
        print(f"Wrote {cpath}: {len(cm.verts)} verts, {len(cm.faces)} tris | X=[{min(cxs):.3f},{max(cxs):.3f}] Y=[{min(cys):.3f},{max(cys):.3f}] Z=[{min(czs):.3f},{max(czs):.3f}]")

    wheel = build_golfcart_wheel()
    wheel_path = os.path.join(models_dir, "Vehicles_GolfCart_Wheel.txt")
    wheel.write_pz_txt(wheel_path)
    wxs = [v[0] for v in wheel.verts]
    wys = [v[1] for v in wheel.verts]
    wzs = [v[2] for v in wheel.verts]
    print(f"Wrote {wheel_path}: {len(wheel.verts)} verts, {len(wheel.faces)} tris")
    print(f"  Wheel bounds: X=[{min(wxs):.3f}, {max(wxs):.3f}] Y=[{min(wys):.3f}, {max(wys):.3f}] Z=[{min(wzs):.3f}, {max(wzs):.3f}]")

    for name, cfg in SKINS.items():
        p = os.path.join(tex_dir, f"vehicle_golfcart_shell_{name}.png")
        generate_shell_texture(cfg, p)
        print(f"Wrote {p}")

    mask_path = os.path.join(tex_dir, "vehicle_golfcart_mask.png")
    generate_mask_texture(mask_path)
    print(f"Wrote {mask_path}")

    lights_path = os.path.join(tex_dir, "vehicle_golfcart_lights.png")
    generate_lights_texture(lights_path)
    print(f"Wrote {lights_path}")

    wheel_tex_path = os.path.join(tex_dir, "vehicle_golfcart_wheel.png")
    generate_wheel_texture(wheel_tex_path)
    print(f"Wrote {wheel_tex_path}")

    cargo_tex_path = os.path.join(tex_dir, "vehicle_golfcart_cargo.png")
    generate_cargo_texture(cargo_tex_path)
    print(f"Wrote {cargo_tex_path}")

    if args.preview:
        white_tex = os.path.join(tex_dir, "vehicle_golfcart_shell_white.png")
        render_preview(body, wheel, white_tex, wheel_tex_path, args.preview)
        print(f"Rendered 3D preview to {args.preview}")

    if args.cargo_preview:
        white_tex = os.path.join(tex_dir, "vehicle_golfcart_shell_white.png")
        render_cargo_preview(body, wheel, white_tex, wheel_tex_path, cargo_tex_path, cargo_meshes, args.cargo_preview)
        print(f"Rendered 4-stage cargo preview to {args.cargo_preview}")


if __name__ == "__main__":
    main()
