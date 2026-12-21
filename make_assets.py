# -*- coding: utf-8 -*-
"""Génère les fonds de Nour (Pillow). Lancer : py -3.12 make_assets.py
Crée assets/bg_mecca_tall.png (téléphone), assets/bg_mecca_wide.png (PC)
et assets/bg_pattern.png (motif géométrique chaleureux pour les quiz)."""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
os.makedirs(OUT, exist_ok=True)
SS = 2  # supersampling


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def gradient(w, h, stops):
    img = Image.new("RGB", (w, h))
    px = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        for i in range(len(stops) - 1):
            (t0, c0), (t1, c1) = stops[i], stops[i + 1]
            if t0 <= t <= t1:
                px.line([(0, y), (w, y)], fill=lerp(c0, c1, (t - t0) / (t1 - t0)))
                break
    return img


def dune(draw, w, base, amp, phase, color, freq=1.0):
    pts = [(0, base * 3)]
    for x in range(0, w + 8, 8):
        y = base + amp * math.sin(x / w * math.pi * 2 * freq + phase) + amp * 0.4 * math.sin(x / w * 9 + phase * 2)
        pts.append((x, y))
    pts.append((w, base * 3))
    draw.polygon(pts, fill=color)


def minaret(d, x, g, u, col, gold, h=34):
    """Minaret : fût fin, deux balcons, lanterne, coiffe pointue et croissant."""
    d.polygon([(x - 0.9 * u, g), (x + 0.9 * u, g), (x + 0.62 * u, g - h * u), (x - 0.62 * u, g - h * u)], fill=col)
    for k, f in ((0.62, 1.55), (0.80, 1.3)):
        yy = g - h * u * k
        d.rectangle([x - f * u, yy - 0.35 * u, x + f * u, yy + 0.35 * u], fill=col)
    d.rectangle([x - 0.85 * u, g - (h + 3.2) * u, x + 0.85 * u, g - h * u], fill=col)
    d.polygon([(x - 0.95 * u, g - (h + 3.2) * u), (x + 0.95 * u, g - (h + 3.2) * u), (x, g - (h + 7.4) * u)], fill=col)
    ty = g - (h + 8.0) * u
    d.ellipse([x - 0.42 * u, ty - 0.42 * u, x + 0.42 * u, ty + 0.42 * u], outline=gold, width=max(2, int(u * 0.16)))
    d.rectangle([x - 0.05 * u, ty, x + 0.05 * u, g - (h + 7.2) * u], fill=gold)
    for i in range(3):  # fenêtres éclairées
        yy = g - h * u * (0.25 + 0.13 * i)
        d.rectangle([x - 0.14 * u, yy, x + 0.14 * u, yy + 0.7 * u], fill=(255, 205, 120, 210))


def dome(d, x, g, r, col, gold):
    d.pieslice([x - r, g - r, x + r, g + r], 180, 360, fill=col)
    d.rectangle([x - 0.06 * r, g - r * 1.28, x + 0.06 * r, g - r * 0.95], fill=gold)


def clock_tower(d, x, g, u, col, gold, glow):
    """Tour de l'horloge : base large, fût central, grande horloge, coiffe et croissant."""
    for dx, w, h in ((-13, 7, 26), (13, 7, 26), (-7.5, 6, 34), (7.5, 6, 34)):  # ailes
        d.rectangle([x + (dx - w / 2) * u, g - h * u, x + (dx + w / 2) * u, g], fill=col)
    d.polygon([(x - 6 * u, g), (x + 6 * u, g), (x + 4.6 * u, g - 46 * u), (x - 4.6 * u, g - 46 * u)], fill=col)
    d.rectangle([x - 8 * u, g - 58 * u, x + 8 * u, g - 44 * u], fill=col)       # bloc de l'horloge
    d.ellipse([x - 6 * u, g - 57 * u, x + 6 * u, g - 45 * u], fill=(250, 238, 205, 255))
    d.ellipse([x - 5.2 * u, g - 56.2 * u, x + 5.2 * u, g - 46.8 * u], outline=(70, 110, 90, 255), width=max(2, int(u * 0.3)))
    d.line([x, g - 51 * u, x, g - 55 * u], fill=(60, 40, 40, 255), width=max(2, int(u * 0.35)))
    d.line([x, g - 51 * u, x + 3 * u, g - 51 * u], fill=(60, 40, 40, 255), width=max(2, int(u * 0.35)))
    d.polygon([(x - 5 * u, g - 58 * u), (x + 5 * u, g - 58 * u), (x + 1 * u, g - 70 * u), (x - 1 * u, g - 70 * u)], fill=col)
    d.rectangle([x - 0.35 * u, g - 76 * u, x + 0.35 * u, g - 70 * u], fill=gold)
    d.ellipse([x - 1.5 * u, g - 79.5 * u, x + 1.5 * u, g - 76.5 * u], outline=gold, width=max(2, int(u * 0.35)))
    for r in range(8):  # étages éclairés
        for c in range(-2, 3):
            if (r + c) % 2 == 0:
                d.rectangle([x + c * 1.6 * u - 0.3 * u, g - (5 + r * 5) * u, x + c * 1.6 * u + 0.3 * u, g - (5 + r * 5 - 1.2) * u],
                            fill=(255, 205, 120, 190))


def kaaba(d, x, g, u, gold):
    """La Kaaba vue en légère perspective, entourée du mataf (foule en cercle)."""
    # sol éclairé du mataf
    d.ellipse([x - 27 * u, g - 4.5 * u, x + 27 * u, g + 8 * u], fill=(255, 226, 170, 120))
    d.ellipse([x - 21 * u, g - 3 * u, x + 21 * u, g + 6 * u], fill=(255, 238, 196, 150))
    w, h, side = 12 * u, 14 * u, 5 * u
    fx0, fx1 = x - w / 2 - side / 2, x + w / 2 - side / 2
    d.polygon([(fx1, g), (fx1 + side, g - 1.2 * u), (fx1 + side, g - h - 1.2 * u), (fx1, g - h)], fill=(18, 12, 16, 255))
    d.rectangle([fx0, g - h, fx1, g], fill=(34, 24, 28, 255))
    d.rectangle([fx0, g - h * 0.80, fx1, g - h * 0.68], fill=gold)               # ceinture dorée (hizam)
    d.polygon([(fx1, g - h * 0.80), (fx1 + side, g - h * 0.80 - 1.2 * u), (fx1 + side, g - h * 0.68 - 1.2 * u), (fx1, g - h * 0.68)],
              fill=shade_c(gold, 0.72))
    d.rectangle([fx0 + w * 0.60, g - h * 0.50, fx0 + w * 0.88, g - 0.2 * u], fill=gold)  # porte
    d.rectangle([fx0 + w * 0.64, g - h * 0.46, fx0 + w * 0.84, g - 0.6 * u], fill=(150, 98, 40, 255))
    for i in range(9):   # calligraphie stylisée sur la ceinture
        xx = fx0 + w * (0.06 + i * 0.09)
        d.line([xx, g - h * 0.77, xx, g - h * 0.71], fill=(120, 76, 24, 255), width=max(1, int(u * 0.18)))
    # foule du tawaf
    import random as _r
    rnd = _r.Random(5)
    for i in range(130):
        a = rnd.random() * math.pi * 2
        rr = rnd.uniform(1.0, 1.0 + 0.45)
        px = x + math.cos(a) * 17 * u * rr
        py = g + 1.2 * u + math.sin(a) * 4.6 * u * rr
        s_ = u * 0.34
        d.ellipse([px - s_, py - s_ * 1.7, px + s_, py + s_ * 0.6], fill=(250, 244, 232, 235))


def shade_c(c, k):
    return (int(c[0] * k), int(c[1] * k), int(c[2] * k), 255)


def skyline(draw, cx, ground, u, accent):
    far = (112, 58, 76, 255)
    mid = (86, 44, 62, 255)
    near = (62, 32, 50, 255)
    # silhouette urbaine lointaine
    for sx, bw, bh in ((-52, 5, 10), (-47, 4, 15), (44, 5, 12), (49, 4, 17), (54, 5, 9), (-58, 6, 8), (60, 5, 11)):
        draw.rectangle([cx + (sx - bw / 2) * u, ground - bh * u, cx + (sx + bw / 2) * u, ground], fill=far)
    clock_tower(draw, cx - 40 * u, ground, u * 0.62, mid, accent, None)
    # Grande Mosquée : galerie à arcades, coupoles, minarets
    x0, x1 = cx - 30 * u, cx + 30 * u
    draw.rectangle([x0, ground - 7 * u, x1, ground], fill=mid)
    n = 22
    step = (x1 - x0) / n
    for i in range(n):
        ax = x0 + step * (i + 0.5)
        draw.rectangle([ax - step * 0.28, ground - 5.2 * u, ax + step * 0.28, ground], fill=(255, 200, 118, 120))
        draw.pieslice([ax - step * 0.28, ground - 6.4 * u, ax + step * 0.28, ground - 4.0 * u], 180, 360, fill=(255, 200, 118, 120))
    for dx in (-22, -11, 11, 22):
        dome(draw, cx + dx * u, ground - 7 * u, 3.2 * u, mid, accent)
    dome(draw, cx - 0.0, ground - 7 * u, 4.2 * u, mid, accent)
    for sx in (-32, -17, 17, 32):
        minaret(draw, cx + sx * u, ground - 0.5 * u, u * 0.62, near if abs(sx) > 20 else mid, accent, h=52)
    minaret(draw, cx - 4.5 * u, ground - 3 * u, u * 0.5, mid, accent, h=40)
    minaret(draw, cx + 4.5 * u, ground - 3 * u, u * 0.5, mid, accent, h=40)
    kaaba(draw, cx, ground + 6 * u, u * 0.62, accent)


def scene(w, h, name, focus_x=0.5):
    W, H = w * SS, h * SS
    img = gradient(W, H, [(0, (58, 33, 70)), (0.32, (143, 62, 78)), (0.55, (232, 124, 70)),
                          (0.72, (248, 184, 98)), (1, (252, 214, 140))])
    d = ImageDraw.Draw(img, "RGBA")
    random.seed(7)
    for _ in range(int(W * H / 60000)):  # quelques étoiles discrètes en haut
        x, y = random.randint(0, W), random.randint(0, int(H * 0.30))
        r = random.choice((2, 2, 3)) * SS / 2
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 238, 205, random.randint(70, 170)))
    # croissant de lune
    mx, my, mr = W * 0.80, H * 0.10, min(W, H) * 0.05
    d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(255, 232, 178, 235))
    d.ellipse([mx - mr * 0.55, my - mr * 1.1, mx + mr * 1.3, my + mr * 0.95], fill=(112, 52, 74, 255))
    # soleil bas + halo
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    sx, sy, sr = W * focus_x, H * 0.66, min(W, H) * 0.30
    for i in range(14, 0, -1):
        rr = sr * (i / 14)
        gd.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], fill=(255, 205, 120, int(12 + (14 - i) * 3)))
    img = Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(SS * 12)))
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([sx - sr * 0.28, sy - sr * 0.28, sx + sr * 0.28, sy + sr * 0.28], fill=(255, 238, 190, 255))
    # montagnes lointaines
    for k, (col, base, amp) in enumerate(((  (150, 80, 92, 255), 0.70, 0.05), ((124, 62, 78, 255), 0.745, 0.045))):
        pts = [(0, H)]
        for x in range(0, W + 10, 10):
            pts.append((x, H * base - abs(math.sin(x / W * (5 + k * 2) + k)) * H * amp * 1.6))
        pts.append((W, H))
        d.polygon(pts, fill=col)
    # skyline
    unit = min(W * 0.96 / 118, H * 0.60 / 50)
    ground = H * 0.80
    skyline(d, W * focus_x, ground, unit, (255, 200, 87, 255))
    # premier plan : esplanade sombre et dunes
    dune(d, W, H * 0.93, H * 0.014, 2.0, (70, 36, 46, 255), 0.9)
    dune(d, W, H * 0.965, H * 0.012, 4.0, (50, 26, 38, 255), 0.7)
    img = img.convert("RGB").resize((w, h), Image.LANCZOS)
    img.save(os.path.join(OUT, name), optimize=True)


def star8(draw, cx, cy, r, color, width):
    pts = []
    for i in range(16):
        a = math.pi / 8 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.62
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    draw.line(pts + [pts[0]], fill=color, width=width, joint="curve")


def pattern(w, h, name):
    W, H = w * SS, h * SS
    img = gradient(W, H, [(0, (52, 30, 42)), (0.6, (84, 44, 48)), (1, (118, 62, 52))]).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    cell = 150 * SS
    for gy in range(-1, H // cell + 2):
        for gx in range(-1, W // cell + 2):
            cx, cy = gx * cell + (cell // 2 if gy % 2 else 0), gy * cell
            star8(d, cx, cy, cell * 0.42, (255, 214, 150, 26), 2 * SS)
            star8(d, cx, cy, cell * 0.22, (255, 214, 150, 20), 2 * SS)
            d.ellipse([cx - 4 * SS, cy - 4 * SS, cx + 4 * SS, cy + 4 * SS], fill=(255, 214, 150, 30))
    vign = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vign)
    vd.rectangle([0, int(H * 0.62), W, H], fill=(20, 8, 12, 70))
    img = Image.alpha_composite(img, vign.filter(ImageFilter.GaussianBlur(SS * 40)))
    img.convert("RGB").resize((w, h), Image.LANCZOS).save(os.path.join(OUT, name), optimize=True)


if __name__ == "__main__":
    scene(900, 1600, "bg_mecca_tall.png", 0.5)
    scene(1600, 900, "bg_mecca_wide.png", 0.5)
    pattern(900, 1600, "bg_pattern.png")
    print("OK")
