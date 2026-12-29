"""
Deterministic, seamless 2K PBR texture authoring for Level 185.

Run with Blender's bundled Python (numpy + OpenImageIO, no Pillow):
    F:/SteamLibrary/steamapps/common/Blender/5.3/python/bin/python.exe tools/generate_level185_textures.py

All frequencies are cycles PER TILE. Albedo is encoded sRGB, normal is OpenGL +Y,
roughness/AO are linear data. Existing l185_* filenames remain authoritative; no
textures are embedded in GLBs and no Level 0 assets are touched.
"""

import os
import time
import numpy as np
import OpenImageIO as oiio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "assets", "textures")
S = 2048


def save_rgb(arr_f01: np.ndarray, name: str) -> None:
    a = np.clip(np.nan_to_num(arr_f01, nan=0.0, posinf=1.0, neginf=0.0), 0.0, 1.0)
    if a.ndim == 2:
        a = np.stack([a, a, a], axis=-1)
    u8_rgb = np.round(a[:, :, :3] * 255.0).astype(np.uint8)
    alpha = np.full((a.shape[0], a.shape[1], 1), 255, dtype=np.uint8)
    u8 = np.concatenate([u8_rgb, alpha], axis=-1)
    path = os.path.join(OUT_DIR, name)
    spec = oiio.ImageSpec(u8.shape[1], u8.shape[0], 4, "uint8")
    out = oiio.ImageOutput.create(path)
    if out is None:
        raise RuntimeError("Cannot create image output: " + path)
    out.open(path, spec)
    out.write_image(u8)
    out.close()
    print("  saved", name, f"({u8.shape[1]}x{u8.shape[0]})", flush=True)


def load_rgb(rel_or_name: str) -> np.ndarray:
    path = rel_or_name if os.path.isabs(rel_or_name) else os.path.join(OUT_DIR, rel_or_name)
    inp = oiio.ImageInput.open(path)
    if inp is None:
        raise FileNotFoundError(path)
    arr = np.array(inp.read_image("uint8"), dtype=np.uint8)
    inp.close()
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)
    return arr[:, :, :3]


def srgb_to_linear(a: np.ndarray) -> np.ndarray:
    a = np.clip(a, 0.0, 1.0)
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def srgb_from_linear(a: np.ndarray) -> np.ndarray:
    a = np.maximum(a, 0.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1.0 / 2.4) - 0.055)


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    # Vector-safe: slate edge wear intentionally supplies per-pixel thresholds.
    den = np.asarray(edge1) - np.asarray(edge0)
    safe_den = np.where(np.abs(den) < 1e-9, 1e-9, den)
    t = np.clip((x - edge0) / safe_den, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def fft_noise(h: int, w: int, fx: float, fy: float, seed: int,
              bandwidth: float = 0.55, anisotropy: float = 1.0) -> np.ndarray:
    """Zero-mean periodic Gaussian-band noise; fx/fy are cycles per full tile."""
    rng = np.random.default_rng(seed)
    white = rng.normal(0.0, 1.0, (h, w)).astype(np.float32)
    spec = np.fft.fft2(white)
    ky = np.fft.fftfreq(h)[:, None] * h
    kx = np.fft.fftfreq(w)[None, :] * w
    sx = max(float(fx), 0.5)
    sy = max(float(fy), 0.5)
    r2 = (kx / sx) ** 2 + (ky / sy) ** 2
    filt = np.exp(-0.5 * r2 / (bandwidth * bandwidth)).astype(np.float32)
    filt[0, 0] = 0.0
    if anisotropy != 1.0:
        filt *= np.exp(-0.5 * (kx / max(sx * anisotropy, 0.5)) ** 2)
    field = np.real(np.fft.ifft2(spec * filt)).astype(np.float32)
    field -= field.mean()
    field /= max(float(field.std()), 1e-7)
    return np.clip(field, -3.5, 3.5)


def periodic_value(h: int, w: int, cells_y: int, cells_x: int, seed: int) -> np.ndarray:
    """Quintic interpolated periodic value noise, without white-noise contamination."""
    rng = np.random.default_rng(seed)
    grid = rng.random((cells_y, cells_x), dtype=np.float32)
    ys = np.linspace(0.0, cells_y, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0.0, cells_x, w, endpoint=False, dtype=np.float32)
    yi = np.floor(ys).astype(np.int32)
    xi = np.floor(xs).astype(np.int32)
    yf = ys - yi
    xf = xs - xi
    u = xf * xf * xf * (xf * (xf * 6.0 - 15.0) + 10.0)
    v = yf * yf * yf * (yf * (yf * 6.0 - 15.0) + 10.0)
    y0, y1 = yi % cells_y, (yi + 1) % cells_y
    x0, x1 = xi % cells_x, (xi + 1) % cells_x
    a = grid[np.ix_(y0, x0)]
    b = grid[np.ix_(y0, x1)]
    c = grid[np.ix_(y1, x0)]
    d = grid[np.ix_(y1, x1)]
    return ((a * (1.0 - u[None, :]) + b * u[None, :]) * (1.0 - v[:, None])
            + (c * (1.0 - u[None, :]) + d * u[None, :]) * v[:, None]).astype(np.float32)


def fbm(h: int, w: int, fx: float, fy: float, octaves: int, seed: int,
        persistence: float = 0.52) -> np.ndarray:
    out = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for i in range(octaves):
        out += amp * fft_noise(h, w, fx * 2.0 ** i, fy * 2.0 ** i,
                               seed + i * 97, bandwidth=0.48)
        norm += amp
        amp *= persistence
    return out / max(norm, 1e-6)


def norm01(a: np.ndarray) -> np.ndarray:
    lo, hi = float(a.min()), float(a.max())
    return (a - lo) / max(hi - lo, 1e-7)


def gauss_blur_periodic(a: np.ndarray, sigma_px: float) -> np.ndarray:
    if sigma_px <= 0.0:
        return a.astype(np.float32)
    h, w = a.shape
    ky = np.fft.fftfreq(h)[:, None]
    kx = np.fft.fftfreq(w)[None, :]
    g = np.exp(-2.0 * np.pi ** 2 * (kx * kx + ky * ky) * sigma_px ** 2).astype(np.float32)
    return np.real(np.fft.ifft2(np.fft.fft2(a.astype(np.float32)) * g)).astype(np.float32)


def height_to_normal(height: np.ndarray, strength: float = 1.0) -> np.ndarray:
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    nx = -dx * strength
    ny = dy * strength
    nz = np.ones_like(height, dtype=np.float32)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-10)
    return np.clip(np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5,
                             nz * inv * 0.5 + 0.5], axis=-1), 0.0, 1.0)


def save_pbr_set(prefix: str, albedo: np.ndarray | None, height: np.ndarray,
                 rough: np.ndarray, normal_strength: float = 1.0,
                 with_albedo: bool = True, ao: np.ndarray | None = None) -> None:
    if with_albedo and albedo is not None:
        save_rgb(albedo, f"{prefix}_albedo.png")
    save_rgb(height_to_normal(height, normal_strength), f"{prefix}_normal.png")
    save_rgb(rough, f"{prefix}_roughness.png")
    if ao is not None:
        save_rgb(ao, f"{prefix}_ao.png")


def voronoi(h: int, w: int, cells_y: int, cells_x: int, jitter: float, seed: int,
            offset_y: float = 0.0, offset_x: float = 0.0):
    rng = np.random.default_rng(seed)
    py = 0.5 + (rng.random((cells_y, cells_x)).astype(np.float32) - 0.5) * jitter
    px = 0.5 + (rng.random((cells_y, cells_x)).astype(np.float32) - 0.5) * jitter
    hashes = rng.random((cells_y, cells_x)).astype(np.float32)
    yy = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None] + offset_y
    xx = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :] + offset_x
    gy = np.floor(yy * cells_y).astype(np.int32)
    gx = np.floor(xx * cells_x).astype(np.int32)
    d1 = np.full((h, w), 1e6, dtype=np.float32)
    d2 = np.full((h, w), 1e6, dtype=np.float32)
    bh = np.zeros((h, w), dtype=np.float32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ny, nx = gy + oy, gx + ox
            cy, cx = ny % cells_y, nx % cells_x
            sy = (ny.astype(np.float32) + py[cy, cx]) / cells_y
            sx = (nx.astype(np.float32) + px[cy, cx]) / cells_x
            dy, dx = (sy - yy) * cells_y, (sx - xx) * cells_x
            dd = dx * dx + dy * dy
            closer = dd < d1
            d2 = np.where(closer, d1, np.minimum(d2, dd))
            d1 = np.where(closer, dd, d1)
            bh = np.where(closer, hashes[cy, cx], bh)
    return np.sqrt(d1), np.sqrt(d2) - np.sqrt(d1), bh


def gen_brick_clay() -> None:
    macro = fbm(S, S, 5, 7, 4, 101)
    sand = fbm(S, S, 95, 110, 3, 202, 0.42)
    warp = fft_noise(S, S, 13, 18, 203)
    pits = np.maximum(0.0, fft_noise(S, S, 135, 160, 304) - 0.95)
    firing = fft_noise(S, S, 3, 4, 305)
    h = 0.60 + 0.055 * sand + 0.075 * macro + 0.012 * warp - pits * 0.085
    lum = np.clip(0.785 + 0.042 * macro + 0.019 * sand - pits * 0.11
                  + 0.022 * firing, 0.54, 0.90)
    col = np.stack([lum * 1.014, lum, lum * 0.974], axis=-1)
    rough = np.clip(0.81 + 0.055 * macro + 0.032 * sand + pits * 0.045, 0.66, 0.95)
    save_pbr_set("l185_brick_clay", col, h, rough, 5.5)


def gen_york_stone() -> None:
    mottle = fbm(S, S, 4, 6, 5, 401)
    mineral = fbm(S, S, 38, 52, 3, 402, 0.43)
    bedding_warp = fft_noise(S, S, 5, 7, 403)
    yy = np.arange(S, dtype=np.float32)[:, None] / S
    bed_phase = yy * 11.0 + 0.10 * bedding_warp + 0.07 * mottle
    bedding = np.sin(bed_phase * 2.0 * np.pi)
    fine = fft_noise(S, S, 185, 210, 404)
    vein = np.abs(np.sin((yy * 7.0 + mottle * 0.09) * 2.0 * np.pi))
    vein_mask = (1.0 - smoothstep(0.018, 0.075, vein)) * 0.055
    h = 0.52 + 0.065 * mottle + 0.027 * mineral + 0.012 * bedding + 0.009 * fine
    lum = np.clip(0.705 + 0.061 * mottle + 0.025 * mineral + 0.013 * bedding
                  + 0.009 * fine - vein_mask, 0.48, 0.84)
    col = np.stack([lum * 1.018, lum, lum * 0.962], axis=-1)
    rough = np.clip(0.78 + 0.065 * mottle + 0.03 * mineral - 0.012 * fine, 0.60, 0.94)
    save_pbr_set("l185_york_stone", col, h, rough, 4.2)


def gen_ballast() -> None:
    # Angular interlocking coarse granite; a finer partially buried fraction fills voids.
    f1, edge, bh = voronoi(S, S, 27, 29, 1.05, 510, 0.137, 0.071)
    warp = fbm(S, S, 24, 28, 3, 511)
    ew = edge + 0.055 * warp
    top = smoothstep(0.018, 0.18, ew)
    dome = np.clip(1.0 - f1 * 0.65, 0.15, 1.0)
    coarse = top * (0.48 + 0.38 * dome) + 0.045 * bh
    f1b, edgeb, bhb = voronoi(S, S, 54, 57, 1.10, 512, 0.311, 0.219)
    fine_stone = smoothstep(0.012, 0.14, edgeb + 0.035 * warp) * (0.20 + 0.10 * bhb)
    fine_stone *= 1.0 - smoothstep(0.38, 0.68, coarse)
    grit = fft_noise(S, S, 180, 195, 513)
    facet = fbm(S, S, 90, 110, 2, 514, 0.38)
    h = np.clip(0.09 + coarse + fine_stone + 0.018 * grit + 0.020 * facet, 0.0, 1.0)
    cavity = 1.0 - smoothstep(0.19, 0.58, h)
    tone_lin = 0.070 + 0.115 * bh + 0.020 * facet + 0.008 * grit
    basalt = smoothstep(0.26, 0.08, bh)
    tone_lin *= 1.0 - basalt * 0.47
    quartz = smoothstep(0.83, 0.98, bh) * 0.045
    tone_lin += quartz
    rgb_lin = np.stack([tone_lin * 1.04, tone_lin, tone_lin * 0.94], axis=-1)
    dust = np.array([0.050, 0.044, 0.036], dtype=np.float32)
    rgb_lin = rgb_lin * (1.0 - cavity[:, :, None] * 0.76) + dust * cavity[:, :, None] * 0.76
    rgb_lin *= (0.80 + 0.20 * smoothstep(0.18, 0.62, h))[:, :, None]
    rough = np.clip(0.82 + 0.08 * cavity + 0.045 * (1.0 - bh) - quartz * 0.7, 0.68, 0.97)
    ao = np.clip(1.0 - cavity * 0.66 - (1.0 - top) * 0.12, 0.28, 1.0)
    save_pbr_set("l185_ballast", srgb_from_linear(rgb_lin), h, rough, 3.3, ao=ao)


def gen_wood(prefix: str, base_rgb: tuple, seed: int, dark_cracks: bool = True) -> None:
    # Long grain follows U. Domain warping avoids perfectly ruled synthetic stripes.
    slow = fbm(S, S, 3, 7, 4, seed, 0.56)
    grain = fbm(S, S, 5, 62, 4, seed + 1, 0.48)
    fibre = fft_noise(S, S, 16, 230, seed + 2)
    xx = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[None, :]
    yy = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[:, None]
    phase = yy * 13.0 + grain * 0.23 + slow * 0.17 + 0.06 * np.sin(xx * 2.0 * np.pi)
    ring_wave = np.sin(phase * 2.0 * np.pi)
    latewood = smoothstep(0.30, 0.92, ring_wave) * 0.12
    pores = smoothstep(0.65, 2.2, fibre) * 0.065
    crack_field = fbm(S, S, 8, 105, 3, seed + 3, 0.44)
    crack = smoothstep(1.25, 2.3, crack_field) * (0.26 if dark_cracks else 0.025)
    h = 0.53 + grain * 0.042 + slow * 0.035 + fibre * 0.008 - latewood * 0.24 - pores - crack
    tone = np.clip(1.0 + slow * 0.13 + grain * 0.11 + fibre * 0.022
                   - latewood - pores * 0.8 - crack * 0.75, 0.42, 1.30)
    base = np.array(base_rgb, dtype=np.float32)
    col = base[None, None, :] * tone[:, :, None]
    col[:, :, 0] *= 1.0 + 0.018 * slow
    col[:, :, 2] *= 1.0 - 0.024 * slow
    rough = np.clip((0.82 if dark_cracks else 0.48) + 0.055 * grain
                    + latewood * 0.30 + pores * 0.65 + crack * 0.30, 0.30, 0.96)
    save_pbr_set(prefix, col, h, rough, 4.8 if dark_cracks else 3.2)


def gen_paint_surface() -> None:
    peel = fft_noise(S, S, 130, 145, 601)
    broad = fbm(S, S, 4, 8, 3, 602)
    wash = fft_noise(S, S, 4, 45, 603)
    micro = fft_noise(S, S, 250, 270, 604)
    h = 0.52 + peel * 0.010 + broad * 0.030 + micro * 0.003
    rough = np.clip(0.39 + 0.042 * peel + 0.040 * broad + 0.025 * wash, 0.25, 0.59)
    save_pbr_set("l185_paint", None, h, rough, 2.8, with_albedo=False)


def gen_metal_surface() -> None:
    brush = fft_noise(S, S, 9, 250, 701)
    mill = fbm(S, S, 55, 100, 3, 702, 0.38)
    cast = fft_noise(S, S, 145, 155, 703)
    h = 0.51 + brush * 0.012 + mill * 0.015 + cast * 0.006
    rough = np.clip(0.34 + brush * 0.025 + mill * 0.040 + cast * 0.018, 0.20, 0.58)
    lum = np.clip(0.69 + brush * 0.022 + mill * 0.025 + cast * 0.009, 0.54, 0.80)
    albedo = np.stack([lum * 0.985, lum, lum * 1.015], axis=-1)
    save_pbr_set("l185_metal", albedo, h, rough, 3.4, with_albedo=True)


def gen_slate() -> None:
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    rows, cols = 8, 4
    ch, cw = S / rows, S / cols
    row = np.floor(yy / ch).astype(np.int32)
    fy = (yy % ch) / ch
    col_f = xx / cw + 0.5 * (row % 2)
    col = np.floor(col_f).astype(np.int32)
    fx = col_f % 1.0
    rng = np.random.default_rng(801)
    tone_tab = rng.random((rows, cols * 2)).astype(np.float32)
    tilt_tab = (rng.random((rows, cols * 2)).astype(np.float32) - 0.5) * 0.045
    tid = tone_tab[row, col % (cols * 2)]
    tilt = tilt_tab[row, col % (cols * 2)]
    cleave = fft_noise(S, S, 10, 180, 802)
    lamina = fft_noise(S, S, 4, 75, 803)
    broad = fbm(S, S, 8, 12, 3, 804)
    edge = np.minimum(np.minimum(fx, 1.0 - fx) * cw, np.minimum(fy, 1.0 - fy) * ch)
    chip_n = fft_noise(S, S, 150, 170, 805)
    edge_w = 3.0 + 1.2 * chip_n
    bevel = smoothstep(edge_w - 1.0, edge_w + 4.0, edge)
    overlap = smoothstep(0.0, 0.055, fy)
    h = 0.42 + bevel * 0.26 + overlap * 0.12 + fy * 0.065 + tilt * (fx - 0.5)
    h += cleave * 0.014 + lamina * 0.012 + broad * 0.020
    gap = (fy < 0.012) | (fx < 0.004)
    h = np.where(gap, 0.18, h)
    tone = np.clip(0.39 + (tid - 0.5) * 0.105 + broad * 0.040 + cleave * 0.025, 0.24, 0.55)
    col_rgb = np.stack([tone * 0.91, tone * 0.98, tone * 1.055], axis=-1)
    weather = smoothstep(0.9, 2.2, broad) * 0.045
    col_rgb += weather[:, :, None] * np.array([0.75, 0.85, 0.48])[None, None, :]
    col_rgb = np.where(gap[:, :, None], np.array([0.095, 0.105, 0.12])[None, None, :], col_rgb)
    rough = np.clip(0.69 + 0.055 * broad + 0.032 * cleave + (1.0 - bevel) * 0.08, 0.51, 0.89)
    save_pbr_set("l185_roof_slate", col_rgb, h, rough, 3.8)


def gen_moquette() -> None:
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    cell = S / 16.0
    cx = (xx % cell) / cell - 0.5
    cy = (yy % cell) / cell - 0.5
    gx = np.floor(xx / cell).astype(np.int32)
    gy = np.floor(yy / cell).astype(np.int32)
    base = np.array([0.115, 0.175, 0.285], dtype=np.float32)
    mid = np.array([0.225, 0.335, 0.49], dtype=np.float32)
    pale = np.array([0.54, 0.60, 0.65], dtype=np.float32)
    ochre = np.array([0.67, 0.46, 0.19], dtype=np.float32)
    red = np.array([0.48, 0.19, 0.16], dtype=np.float32)
    diamond = np.abs(cx) + np.abs(cy)
    ring = 1.0 - smoothstep(0.022, 0.064, np.abs(diamond - 0.265))
    inner = (1.0 - smoothstep(0.080, 0.125, np.maximum(np.abs(cx), np.abs(cy))))
    dot_h = (1.0 - smoothstep(0.035, 0.075, np.abs(cy))) * (1.0 - smoothstep(0.025, 0.065, np.abs(np.abs(cx) - 0.36)))
    dot_v = (1.0 - smoothstep(0.035, 0.075, np.abs(cx))) * (1.0 - smoothstep(0.025, 0.065, np.abs(np.abs(cy) - 0.36)))
    even = ((gx + gy) % 2 == 0)
    m_mid = np.maximum(ring, inner * (~even))
    m_pale = np.maximum(inner * even, dot_h)
    m_ochre = dot_v * (1.0 - dot_h)
    pin = (1.0 - smoothstep(0.018, 0.040, np.maximum(np.abs(cx), np.abs(cy)))) * ((gx % 4 == 0) & (gy % 4 == 0))
    out = np.zeros((S, S, 3), dtype=np.float32) + base
    out = out * (1.0 - m_mid[:, :, None]) + mid * m_mid[:, :, None]
    out = out * (1.0 - m_pale[:, :, None]) + pale * m_pale[:, :, None]
    out = out * (1.0 - m_ochre[:, :, None]) + ochre * m_ochre[:, :, None]
    out = out * (1.0 - pin[:, :, None]) + red * pin[:, :, None]
    warp = np.sin(xx * 2.0 * np.pi / 5.2)
    weft = np.sin(yy * 2.0 * np.pi / 5.2)
    yarn = warp * 0.45 + weft * 0.45 + warp * weft * 0.10
    fuzz = fft_noise(S, S, 185, 205, 901)
    nap = fbm(S, S, 38, 45, 2, 902)
    tone = 1.0 + yarn * 0.060 + fuzz * 0.026 + nap * 0.020
    out *= tone[:, :, None]
    h = 0.50 + yarn * 0.033 + fuzz * 0.008 + (m_mid + m_pale) * 0.018
    rough = np.clip(0.88 + nap * 0.035 - yarn * 0.018, 0.78, 0.97)
    save_pbr_set("l185_moquette", out, h, rough, 3.2)


def gen_lino() -> None:
    cloud = fbm(S, S, 7, 9, 4, 950)
    fine = fbm(S, S, 75, 90, 3, 951, 0.42)
    rng = np.random.default_rng(952)
    grain = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)
    grain = gauss_blur_periodic(grain, 1.25)
    grain /= max(float(grain.std()), 1e-6)
    light_chip = smoothstep(0.45, 1.65, grain)
    dark_chip = smoothstep(0.55, 1.75, -grain)
    tiny = smoothstep(1.0, 2.1, fine) * 0.20
    base = np.array([0.205, 0.245, 0.295], dtype=np.float32)
    col = np.zeros((S, S, 3), dtype=np.float32) + base
    col *= (1.0 + cloud * 0.055 + fine * 0.025)[:, :, None]
    col = col * (1.0 - light_chip[:, :, None] * 0.62) + np.array([0.40, 0.43, 0.45]) * light_chip[:, :, None] * 0.62
    col *= 1.0 - dark_chip[:, :, None] * 0.18
    col += tiny[:, :, None] * np.array([0.08, 0.075, 0.065])
    scuff = fft_noise(S, S, 7, 70, 953)
    h = 0.50 + cloud * 0.012 + grain * 0.006 + fine * 0.004
    rough = np.clip(0.49 + cloud * 0.040 + fine * 0.025 + scuff * 0.025, 0.34, 0.66)
    save_pbr_set("l185_lino", col, h, rough, 1.8)


def gen_leather() -> None:
    f1, edge, bh = voronoi(S, S, 72, 76, 0.88, 980)
    warp = fbm(S, S, 20, 23, 3, 981)
    pebble = smoothstep(0.015, 0.24, edge + warp * 0.025)
    pores = fft_noise(S, S, 160, 180, 982)
    patina = fbm(S, S, 5, 7, 4, 983)
    h = 0.35 + pebble * 0.32 + bh * 0.035 + pores * 0.008
    tone = 0.88 + pebble * 0.10 + patina * 0.10 + pores * 0.018
    col = np.array([0.335, 0.205, 0.125], dtype=np.float32)[None, None, :] * tone[:, :, None]
    rough = np.clip(0.48 + (1.0 - pebble) * 0.19 + patina * 0.045 + pores * 0.018, 0.36, 0.77)
    save_pbr_set("l185_leather", col, h, rough, 3.0)


def gen_cast_iron() -> None:
    cast = fbm(S, S, 110, 125, 3, 1201, 0.40)
    hammer = fbm(S, S, 24, 30, 3, 1202)
    soot = fbm(S, S, 4, 7, 4, 1203)
    pit = smoothstep(1.05, 2.25, cast)
    h = 0.51 + cast * 0.018 + hammer * 0.022 - pit * 0.045
    lum = np.clip(0.245 + soot * 0.026 + hammer * 0.017 - pit * 0.035, 0.14, 0.33)
    col = np.stack([lum * 0.98, lum * 0.965, lum], axis=-1)
    rough = np.clip(0.59 + soot * 0.065 + cast * 0.025 + pit * 0.08, 0.42, 0.85)
    save_pbr_set("l185_cast_iron", col, h, rough, 3.8)


def gen_rail_steel() -> None:
    brush = fft_noise(S, S, 5, 270, 1301)
    roll = fbm(S, S, 20, 100, 3, 1302, 0.40)
    stain = fbm(S, S, 4, 7, 4, 1303)
    h = 0.51 + brush * 0.008 + roll * 0.010
    lum = np.clip(0.62 + brush * 0.025 + roll * 0.018 + stain * 0.028, 0.42, 0.76)
    col = np.stack([lum * 0.98, lum, lum * 1.025], axis=-1)
    rough = np.clip(0.235 + brush * 0.024 + roll * 0.025 + stain * 0.055, 0.13, 0.45)
    save_pbr_set("l185_rail_steel", col, h, rough, 2.4)


def gen_rail_rust() -> None:
    scale = fbm(S, S, 9, 13, 5, 1401)
    flake = fbm(S, S, 65, 80, 3, 1402, 0.45)
    pit = smoothstep(0.85, 2.0, flake)
    h = 0.49 + scale * 0.045 + flake * 0.030 - pit * 0.040
    t = np.clip(0.50 + scale * 0.23 + flake * 0.10, 0.0, 1.0)
    dark = np.array([0.19, 0.135, 0.10], dtype=np.float32)
    orange = np.array([0.43, 0.245, 0.125], dtype=np.float32)
    col = dark[None, None, :] * (1.0 - t[:, :, None]) + orange[None, None, :] * t[:, :, None]
    col *= (1.0 - pit * 0.14)[:, :, None]
    rough = np.clip(0.79 + scale * 0.055 + flake * 0.035 + pit * 0.06, 0.62, 0.97)
    save_pbr_set("l185_rail_rust", col, h, rough, 4.2)


def gen_coach_wall() -> None:
    linen_v = fft_noise(S, S, 4, 150, 1501)
    linen_h = fft_noise(S, S, 140, 5, 1502)
    cloud = fbm(S, S, 5, 7, 3, 1503)
    xx = np.linspace(0.0, 1.0, S, endpoint=False, dtype=np.float32)[None, :]
    seam_d = np.minimum(xx, 1.0 - xx) * S
    seam = np.exp(-(seam_d / 1.8) ** 2)
    h = 0.51 + linen_v * 0.008 + linen_h * 0.006 + cloud * 0.015 - seam * 0.035
    lum = np.clip(0.805 + cloud * 0.020 + linen_v * 0.009 + linen_h * 0.006 - seam * 0.07, 0.67, 0.87)
    col = np.stack([lum * 1.015, lum, lum * 0.94], axis=-1)
    rough = np.clip(0.57 + cloud * 0.035 + linen_v * 0.020 + seam * 0.09, 0.43, 0.75)
    save_pbr_set("l185_coach_wall", col, h, rough, 2.0)


def gen_rubber() -> None:
    grain = fbm(S, S, 120, 135, 3, 1601, 0.40)
    mould = fbm(S, S, 8, 11, 3, 1602)
    h = 0.50 + grain * 0.012 + mould * 0.015
    lum = np.clip(0.15 + mould * 0.013 + grain * 0.008, 0.10, 0.20)
    col = np.stack([lum * 0.96, lum * 0.94, lum], axis=-1)
    rough = np.clip(0.84 + grain * 0.035 + mould * 0.035, 0.70, 0.96)
    save_pbr_set("l185_rubber", col, h, rough, 2.3)


# ---------------------------------------------------------------------------
# Typography-derived physical surface maps
# ---------------------------------------------------------------------------

def derive_splitflap_maps(side_key: str) -> None:
    w, h = 4096, 2048
    albedo_path = f"l185_splitflap_{side_key}_albedo.png"
    alb = load_rgb(albedo_path).astype(np.float32) / 255.0
    cols, rows = 38, 20
    cw, ch = w / float(cols), h / float(rows)
    x = np.arange(w, dtype=np.float32)[None, :]
    y = np.arange(h, dtype=np.float32)[:, None]
    fx, fy = (x % cw) / cw, (y % ch) / ch
    ex = np.minimum(x % cw, cw - (x % cw))
    ey_half = np.abs(y - (np.floor(y / ch) + 0.5) * ch)
    ey_edge = np.minimum(y % ch, ch - (y % ch))
    rng = np.random.default_rng(1201 if side_key == "pos" else 1307)
    tilt_x_tab = (rng.random((rows, cols)).astype(np.float32) - 0.5) * 0.055
    tilt_y_tab = (rng.random((rows, cols)).astype(np.float32) - 0.5) * 0.045
    off_tab = (rng.random((rows, cols)).astype(np.float32) - 0.5) * 0.045
    rough_tab = rng.random((rows, cols)).astype(np.float32)
    row_lut = np.clip(np.floor(np.arange(h, dtype=np.float32) / ch).astype(np.int32), 0, rows - 1)
    col_lut = np.clip(np.floor(np.arange(w, dtype=np.float32) / cw).astype(np.int32), 0, cols - 1)
    txx = tilt_x_tab[np.ix_(row_lut, col_lut)]
    tyy = tilt_y_tab[np.ix_(row_lut, col_lut)]
    off = off_tab[np.ix_(row_lut, col_lut)]
    rjit = rough_tab[np.ix_(row_lut, col_lut)]
    half_step = np.where(fy < 0.5, 0.80, 0.73).astype(np.float32)
    dome = 0.034 * np.sin(np.pi * fx) + 0.016 * np.sin(2.0 * np.pi * fy)
    hh = half_step + dome + off + txx * (fx - 0.5) + tyy * (fy - 0.5)
    v_gap = smoothstep(0.5, 2.8, ex)
    h_gap = smoothstep(0.65, 3.2, ey_half)
    edge_gap = smoothstep(0.5, 2.6, ey_edge)
    seam_factor = v_gap * h_gap * edge_gap
    hh = hh * seam_factor + 0.20 * (1.0 - seam_factor)
    # The horizontal hinge is a genuine shadowed mechanical recess, not glossy tape.
    hinge_shadow = np.exp(-((ey_half - 2.5) / 1.5) ** 2) * 0.035
    hh -= hinge_shadow
    micro = fft_noise(h, w, 260, 190, 1701 if side_key == "pos" else 1702)
    hh += micro * 0.0018
    hh = gauss_blur_periodic(hh, 0.55)
    save_rgb(height_to_normal(hh, 1.45), f"l185_splitflap_{side_key}_normal.png")
    lum = alb[:, :, 0] * 0.299 + alb[:, :, 1] * 0.587 + alb[:, :, 2] * 0.114
    ink = smoothstep(0.22, 0.58, lum)
    rough = 0.59 + (rjit - 0.5) * 0.075 + micro * 0.010
    rough = rough * (1.0 - ink) + 0.45 * ink
    rough += (1.0 - seam_factor) * 0.31
    save_rgb(np.clip(rough, 0.38, 0.96), f"l185_splitflap_{side_key}_roughness.png")
    print("  derived split-flap physical maps", side_key, flush=True)


def derive_sign_maps(prefix: str, kind: str) -> None:
    alb_u8 = load_rgb(f"{prefix}_albedo.png")
    h, w = alb_u8.shape[0], alb_u8.shape[1]
    alb = alb_u8.astype(np.float32) / 255.0
    lum = alb[:, :, 0] * 0.299 + alb[:, :, 1] * 0.587 + alb[:, :, 2] * 0.114
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = np.minimum(xx, w - 1 - xx)
    ny = np.minimum(yy, h - 1 - yy)
    pixel_edge = np.minimum(nx, ny)  # true pixels: never stretch grooves on 2:1/4:1 signs
    glaze = fft_noise(h, w, max(4, int(w / 150)), max(3, int(h / 150)), 1801 + w + h)
    dust = fbm(h, w, 4, 4, 3, 1802 + h)
    enamel_wave = glaze * 0.0055 + dust * 0.006
    if kind == "plate":
        border_groove = np.exp(-((pixel_edge - 36.0) / 2.4) ** 2)
        bevel = smoothstep(4.0, 16.0, pixel_edge) * 0.045
        hh = 0.44 + bevel + 0.055 * lum - 0.12 * border_groove + enamel_wave
        rough = np.clip(0.275 + 0.055 * dust + 0.025 * glaze + border_groove * 0.20, 0.22, 0.58)
        save_pbr_set(prefix, None, hh, rough, 1.5, with_albedo=False)
    elif kind == "wayfinding":
        hh = 0.45 + 0.045 * lum + enamel_wave
        rough = np.clip(0.285 + 0.060 * dust + 0.020 * glaze, 0.23, 0.48)
        save_pbr_set(prefix, None, hh, rough, 1.4, with_albedo=False)
    elif kind == "clock":
        r = np.sqrt((xx - w * 0.5) ** 2 + (yy - h * 0.5) ** 2) / (w * 0.5)
        bezel_lip = np.exp(-((r - 0.945) / 0.010) ** 2) * 0.065
        dial_age = (1.0 - smoothstep(0.25, 0.97, r)) * dust * 0.005
        hh = 0.46 + bezel_lip + enamel_wave + dial_age
        rough = np.clip(0.32 + dust * 0.045 + glaze * 0.015, 0.26, 0.48)
        save_pbr_set(prefix, None, hh, rough, 1.25, with_albedo=False)
    elif kind == "coach_dest":
        border_groove = np.exp(-((pixel_edge - 28.0) / 2.0) ** 2)
        hh = 0.45 + 0.04 * lum - 0.08 * border_groove + enamel_wave
        rough = np.clip(0.27 + dust * 0.055 + glaze * 0.018 + border_groove * 0.15, 0.22, 0.53)
        save_pbr_set(prefix, None, hh, rough, 1.4, with_albedo=False)


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    started = time.time()
    print("Authoring Level 185 seamless 2K PBR texture library...", flush=True)
    gen_brick_clay()
    gen_york_stone()
    gen_ballast()
    gen_wood("l185_wood_dark", (0.245, 0.19, 0.14), 1101, dark_cracks=True)
    gen_wood("l185_wood_warm", (0.53, 0.355, 0.205), 1102, dark_cracks=False)
    gen_paint_surface()
    gen_metal_surface()
    gen_slate()
    gen_moquette()
    gen_lino()
    gen_leather()
    gen_cast_iron()
    gen_rail_steel()
    gen_rail_rust()
    gen_coach_wall()
    gen_rubber()
    print("Deriving calibrated signage normal/roughness maps...", flush=True)
    for sk in ("pos", "neg"):
        derive_splitflap_maps(sk)
    for k in ("p1", "p2", "p3", "p4", "n1", "n2", "n3", "n4"):
        derive_sign_maps(f"l185_sign_num_{k}", "plate")
    derive_sign_maps("l185_sign_way_out", "wayfinding")
    derive_sign_maps("l185_sign_entrance", "wayfinding")
    derive_sign_maps("l185_clock_face", "clock")
    for i in range(6):
        derive_sign_maps(f"l185_coach_dest_{i}", "coach_dest")
    print(f"Level 185 texture authoring complete in {time.time() - started:.1f}s", flush=True)


if __name__ == "__main__":
    main()
