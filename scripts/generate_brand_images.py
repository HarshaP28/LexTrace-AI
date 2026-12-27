"""Generate two bespoke, supersampled high-resolution editorial brand illustrations (1600x900 PNG)
for LexTrace AI in exact midnight-navy (#07101f) and antique-brass (#b89352) palette.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT_DIR = Path(__file__).resolve().parents[1] / "frontend" / "public" / "images"
OUT_DIR.mkdir(parents=True, exist_ok=True)

W, H = 3200, 1800  # 2x supersampled -> Lanczos downscale to 1600x900
NAVY_DEEP = (7, 16, 31)
NAVY_MID = (13, 29, 54)
NAVY_LIGHT = (24, 48, 86)
BRASS = (184, 147, 82)
BRASS_BRIGHT = (233, 217, 184)
EMERALD = (52, 211, 153)
SKY = (96, 165, 250)


def radial_bg(draw_size: tuple[int, int], glow_centers: list[tuple[float, float, float, tuple[int, int, int], int]]) -> Image.Image:
    base = Image.new("RGBA", draw_size, NAVY_DEEP + (255,))
    # Subtle vertical vignette gradient
    grad = Image.new("RGBA", draw_size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    steps = 120
    for i in range(steps):
        t = i / steps
        r = int(NAVY_DEEP[0] + (NAVY_MID[0] - NAVY_DEEP[0]) * math.sin(t * math.pi))
        g = int(NAVY_DEEP[1] + (NAVY_MID[1] - NAVY_DEEP[1]) * math.sin(t * math.pi))
        b = int(NAVY_DEEP[2] + (NAVY_MID[2] - NAVY_DEEP[2]) * math.sin(t * math.pi))
        y0 = int(t * draw_size[1])
        y1 = int(((i + 1) / steps) * draw_size[1]) + 2
        gd.rectangle([0, y0, draw_size[0], y1], fill=(r, g, b, 255))
    base = Image.alpha_composite(base, grad)

    for cx, cy, rad, color, alpha in glow_centers:
        glow = Image.new("RGBA", draw_size, (0, 0, 0, 0))
        gld = ImageDraw.Draw(glow)
        gld.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=color + (alpha,))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=rad * 0.42))
        base = Image.alpha_composite(base, glow)
    return base


def build_hero_legal_ai() -> Path:
    img = radial_bg(
        (W, H),
        [
            (W * 0.22, H * 0.25, 760, BRASS, 72),
            (W * 0.72, H * 0.56, 900, SKY, 65),
            (W * 0.52, H * 0.48, 520, BRASS_BRIGHT, 38),
        ],
    )
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # Architectural fine grid
    grid_step = 110
    for x in range(0, W, grid_step):
        d.line([(x, 0), (x, H)], fill=(255, 255, 255, 13), width=2)
    for y in range(0, H, grid_step):
        d.line([(0, y), (W, y)], fill=(255, 255, 255, 13), width=2)

    # Subtle concentric astrolabe arcs
    cx, cy = int(W * 0.5), int(H * 0.5)
    for rad, alpha, w in [(480, 38, 3), (700, 26, 2), (960, 18, 2), (1220, 14, 2)]:
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=BRASS + (alpha,), width=w)

    # 4 floating isometric glass statutory slabs (representing the 4 official Indian statutes!)
    slab_specs = [
        (cx - 560, cy + 280, 920, 360, 0.90),  # IT Act 2000
        (cx - 380, cy + 90, 920, 360, 0.94),   # DPDP Act 2023
        (cx - 200, cy - 100, 920, 360, 0.97),  # IT Rules 2021
        (cx - 20, cy - 290, 920, 360, 1.00),   # DPDP Rules 2025
    ]

    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer)

    def iso_quad(x: float, y: float, w: float, h: float) -> list[tuple[float, float]]:
        return [
            (x, y),
            (x + w * 0.72, y - h * 0.58),
            (x + w * 1.18, y - h * 0.14),
            (x + w * 0.46, y + h * 0.44),
        ]

    anchor_nodes: list[tuple[float, float]] = []
    for idx, (sx, sy, sw, sh, bright) in enumerate(slab_specs):
        pts = iso_quad(sx, sy, sw, sh)
        # Drop extrusion edge for 3D glass thickness
        thick = 26
        bottom_pts = [(px, py + thick) for px, py in pts]
        d.polygon([pts[3], pts[2], bottom_pts[2], bottom_pts[3]], fill=(7, 15, 29, 210))
        d.polygon([pts[0], pts[3], bottom_pts[3], bottom_pts[0]], fill=(10, 22, 42, 220))

        # Main glass top surface
        fill_col = (
            int(16 + idx * 5),
            int(34 + idx * 8),
            int(64 + idx * 10),
            int(195 * bright),
        )
        d.polygon(pts, fill=fill_col, outline=BRASS_BRIGHT + (165,), width=4)
        # Brass inner highlight lines simulating statutory clauses
        for row in range(1, 5):
            t = row / 5.5
            p_left = (
                pts[0][0] + (pts[3][0] - pts[0][0]) * t + 75,
                pts[0][1] + (pts[3][1] - pts[0][1]) * t - 25,
            )
            seg_scale = 0.62 if row != 3 else 0.42
            p_right = (
                p_left[0] + (pts[1][0] - pts[0][0]) * seg_scale,
                p_left[1] + (pts[1][1] - pts[0][1]) * seg_scale,
            )
            line_col = BRASS_BRIGHT + (140,) if row == 1 else (255, 255, 255, 58)
            d.line([p_left, p_right], fill=line_col, width=7 if row == 1 else 4)

        # Register anchor nodes on slab corners/edges
        anchor_nodes.append(((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2))
        anchor_nodes.append(((pts[2][0] + pts[3][0]) / 2, (pts[2][1] + pts[3][1]) / 2))
        anchor_nodes.append((pts[1][0] - 80, pts[1][1] + 55))

    # Ambient citation constellation network around slabs
    outer_nodes = [
        (460, 420), (620, 760), (420, 1180), (880, 1430),
        (2320, 340), (2660, 620), (2740, 1120), (2380, 1420),
        (1650, 220), (1440, 1520), (2020, 290), (960, 310),
    ]
    all_nodes = anchor_nodes + outer_nodes

    # Draw delicate citation threads connecting neighboring nodes
    for i, (x1, y1) in enumerate(all_nodes):
        for j in range(i + 1, len(all_nodes)):
            x2, y2 = all_nodes[j]
            dist = math.hypot(x2 - x1, y2 - y1)
            if 180 < dist < 690:
                alpha = int(125 * (1 - dist / 740))
                col = BRASS_BRIGHT if (i + j) % 3 == 0 else BRASS
                d.line([(x1, y1), (x2, y2)], fill=col + (alpha,), width=3)
                gd.line([(x1, y1), (x2, y2)], fill=col + (alpha // 2,), width=8)

    # Glowing verification nodes (emerald & antique gold)
    for i, (nx, ny) in enumerate(all_nodes):
        is_verified = i < len(anchor_nodes)
        rad = 18 if is_verified else 11
        col = EMERALD if (is_verified and i % 3 == 0) else BRASS_BRIGHT
        gd.ellipse([nx - rad * 2.5, ny - rad * 2.5, nx + rad * 2.5, ny + rad * 2.5], fill=col + (120,))
        d.ellipse([nx - rad, ny - rad, nx + rad, ny + rad], fill=col + (255,), outline=NAVY_DEEP + (220,), width=4)
        if is_verified:
            d.ellipse([nx - rad * 1.9, ny - rad * 1.9, nx + rad * 1.9, ny + rad * 1.9], outline=col + (130,), width=2)

    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=18))
    out = Image.alpha_composite(img, glow_layer)
    out = Image.alpha_composite(out, overlay)

    # Crisp brass accent hairline frame
    fd = ImageDraw.Draw(out)
    fd.rectangle([58, 58, W - 58, H - 58], outline=BRASS + (85,), width=3)
    fd.rectangle([78, 78, W - 78, H - 78], outline=(255, 255, 255, 24), width=2)

    final = out.resize((1600, 900), Image.Resampling.LANCZOS).convert("RGB")
    path = OUT_DIR / "hero-legal-ai.png"
    final.save(path, optimize=True, quality=92)
    return path


def build_verified_corpus() -> Path:
    img = radial_bg(
        (W, H),
        [
            (W * 0.5, H * 0.48, 860, BRASS, 82),
            (W * 0.18, H * 0.80, 640, EMERALD, 36),
            (W * 0.82, H * 0.22, 680, SKY, 48),
        ],
    )
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    gd = ImageDraw.Draw(glow)

    # Subtle dot matrix
    for x in range(80, W, 120):
        for y in range(80, H, 120):
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255, 18))

    cx, cy = W // 2, H // 2

    # Cryptographic concentric integrity seal rings (SHA-256 visual metaphor)
    for rad, alpha, width in [(690, 42, 3), (620, 75, 4), (540, 120, 5), (465, 50, 2)]:
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=BRASS + (alpha,), width=width)
    # Precision tick marks around ring (64 ticks -> SHA-256 hex digest motif!)
    for i in range(64):
        ang = (i / 64) * 2 * math.pi
        r_in = 568 if i % 4 == 0 else 582
        r_out = 608
        x1, y1 = cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in
        x2, y2 = cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out
        col = BRASS_BRIGHT + (210,) if i % 8 == 0 else BRASS + (120,)
        d.line([(x1, y1), (x2, y2)], fill=col, width=5 if i % 8 == 0 else 3)

    # Stylized minimal Scales of Justice in brushed brass inside the seal
    # Central pillar
    gd.line([(cx, cy - 300), (cx, cy + 280)], fill=BRASS + (110,), width=22)
    d.line([(cx, cy - 300), (cx, cy + 280)], fill=BRASS_BRIGHT + (245,), width=14)
    # Pillar base pedestal
    d.rounded_rectangle([cx - 210, cy + 265, cx + 210, cy + 305], radius=16, fill=BRASS + (235,), outline=BRASS_BRIGHT + (240,), width=3)
    d.rounded_rectangle([cx - 130, cy + 230, cx + 130, cy + 268], radius=12, fill=NAVY_LIGHT + (240,), outline=BRASS_BRIGHT + (210,), width=3)
    # Top finial diamond
    d.polygon([(cx, cy - 355), (cx + 34, cy - 305), (cx, cy - 255), (cx - 34, cy - 305)], fill=BRASS_BRIGHT + (255,))

    # Crossbeam
    beam_y = cy - 210
    beam_half = 330
    d.line([(cx - beam_half, beam_y), (cx + beam_half, beam_y)], fill=BRASS_BRIGHT + (250,), width=12)
    gd.line([(cx - beam_half, beam_y), (cx + beam_half, beam_y)], fill=BRASS + (130,), width=24)

    # Left & Right hanging pans
    for side in (-1, 1):
        px = cx + side * beam_half
        pan_y = cy + 60
        pan_r = 128
        d.ellipse([px - 14, beam_y - 14, px + 14, beam_y + 14], fill=BRASS_BRIGHT + (255,))
        d.line([(px, beam_y), (px - pan_r + 14, pan_y)], fill=BRASS_BRIGHT + (185,), width=4)
        d.line([(px, beam_y), (px + pan_r - 14, pan_y)], fill=BRASS_BRIGHT + (185,), width=4)
        d.line([(px, beam_y), (px, pan_y)], fill=BRASS + (120,), width=3)
        # Crescent brass bowl
        d.chord([px - pan_r, pan_y - 54, px + pan_r, pan_y + 72], start=0, end=180, fill=BRASS + (235,), outline=BRASS_BRIGHT + (245,), width=4)
        # Glowing emerald verification dot above each pan
        gd.ellipse([px - 34, pan_y - 84, px + 34, pan_y - 16], fill=EMERALD + (120,))
        d.ellipse([px - 10, pan_y - 60, px + 10, pan_y - 40], fill=EMERALD + (255,))

    # 4 minimalist stacked law volumes flanking left & right bottom
    for side in (-1, 1):
        bx_base = cx + side * 990
        for lvl in range(4):
            bw = 440 - lvl * 28
            bh = 86
            by = H - 250 - lvl * (bh + 18)
            x0 = bx_base - bw // 2
            x1 = bx_base + bw // 2
            d.rounded_rectangle(
                [x0, by, x1, by + bh],
                radius=14,
                fill=(15 + lvl * 4, 30 + lvl * 6, 56 + lvl * 8, 225),
                outline=BRASS + (175,),
                width=4,
            )
            # Spine gold bands & cream page stripe
            d.rectangle([x0 + 38, by + 16, x0 + 50, by + bh - 16], fill=BRASS_BRIGHT + (210,))
            d.rectangle([x0 + 68, by + 16, x0 + 76, by + bh - 16], fill=BRASS + (160,))
            d.line([(x0 + 115, by + bh // 2), (x1 - 55, by + bh // 2)], fill=(252, 252, 250, 95), width=6)

    # Fine emerald verification crest badge at top center of inner pillar
    gd.ellipse([cx - 60, cy - 110, cx + 60, cy + 10], fill=EMERALD + (110,))
    d.ellipse([cx - 42, cy - 92, cx + 42, cy - 8], fill=NAVY_DEEP + (245,), outline=EMERALD + (240,), width=5)
    d.line([(cx - 18, cy - 50), (cx - 4, cy - 35), (cx + 22, cy - 66)], fill=EMERALD + (255,), width=7, joint="curve")

    glow = glow.filter(ImageFilter.GaussianBlur(radius=22))
    out = Image.alpha_composite(img, glow)
    out = Image.alpha_composite(out, overlay)

    fd = ImageDraw.Draw(out)
    fd.rectangle([58, 58, W - 58, H - 58], outline=BRASS + (85,), width=3)
    fd.rectangle([78, 78, W - 78, H - 78], outline=(255, 255, 255, 24), width=2)

    final = out.resize((1600, 900), Image.Resampling.LANCZOS).convert("RGB")
    path = OUT_DIR / "verified-corpus.png"
    final.save(path, optimize=True, quality=92)
    return path


if __name__ == "__main__":
    p1 = build_hero_legal_ai()
    p2 = build_verified_corpus()
    print(f"Generated: {p1} ({p1.stat().st_size:,} bytes)")
    print(f"Generated: {p2} ({p2.stat().st_size:,} bytes)")
