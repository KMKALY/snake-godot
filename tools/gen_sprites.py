# -*- coding: utf-8 -*-
"""Genera sprites de plastilina (claymation) para Stop Motion Snake.

Cada pieza se renderiza como un heightfield con iluminacion lambertiana +
especular suave, moteado de color, borde irregular y sombra de contacto.
3 frames por pieza con deformaciones leves (como plastilina re-moldeada).
"""
import numpy as np
from PIL import Image, ImageFilter, ImageDraw, ImageFont
import os

OUT = r"C:\Users\Kevin\Documents\Godot Games\Snake\assets"
S = 256

# ---------- helpers ----------

def smooth_noise(size, cells, rng):
    """Ruido suave en [-0.5, 0.5] (random low-res -> upscale bicubico).

    size puede ser un int (cuadrado) o una tupla (ancho, alto)."""
    if isinstance(size, tuple):
        w, h = size
    else:
        w = h = size
    ch = max(2, int(round(cells * h / w)))
    lo = rng.random((ch, cells)).astype(np.float32)
    img = Image.fromarray((lo * 255).astype(np.uint8), 'L').resize((w, h), Image.BICUBIC)
    return np.asarray(img).astype(np.float32) / 255.0 - 0.5


def coords(size):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    return x, y


def blob_distance(size, cx, cy, r, phases, amps, stretch=(1.0, 1.0)):
    """Campo de distancia normalizado (d<1 = adentro) de un blob irregular."""
    x, y = coords(size)
    dx = (x - cx) / stretch[0]
    dy = (y - cy) / stretch[1]
    rho = np.hypot(dx, dy)
    th = np.arctan2(dy, dx)
    rr = np.ones_like(th)
    for (k, ph), a in zip(phases, amps):
        rr += a * np.sin(k * th + ph)
    return rho / (r * np.maximum(rr, 0.35))


def dome_height(d, flat=0.55):
    return np.clip(1.0 - d ** 2, 0.0, 1.0) ** flat


def clay_surface(height, rng, size=S, lumps=0.16, ridges=0.018):
    """Agrega bollos grandes y arrugas finas tipo huella digital."""
    inside = height > 0.001
    h = height.copy()
    # los bollos solo en el interior: en el borde generan aspecto "peludo"
    h += lumps * smooth_noise(size, 9, rng) * inside * np.clip((height - 0.18) / 0.4, 0, 1)
    h += ridges * smooth_noise(size, 46, rng) * inside
    # suavizado: la plastilina no tiene grano fino, es lisa con bollos
    img = Image.fromarray(np.clip(h * 255, 0, 255).astype(np.uint8), 'L').filter(ImageFilter.GaussianBlur(1.6))
    h = np.asarray(img).astype(np.float32) / 255.0 * inside
    return np.clip(h, 0.0, None)


def shade(height, base_rgb, rng, size=S, spec_amt=0.16, mottle=0.05, zscale=30.0):
    """Iluminacion: luz arriba-izquierda, difusa + especular ancho (brillo de plastilina)."""
    h = height * zscale
    gy, gx = np.gradient(h)
    n = np.dstack([-gx, -gy, np.full_like(h, 3.4)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    L = np.array([-0.48, -0.60, 0.64], np.float32)
    L /= np.linalg.norm(L)
    diff = np.clip(n @ L, 0, 1)
    Hv = L + np.array([0, 0, 1], np.float32)
    Hv /= np.linalg.norm(Hv)
    spec = np.clip(n @ Hv, 0, 1) ** 12 * spec_amt
    base = np.array(base_rgb, np.float32)
    mot = 1.0 + smooth_noise(size, 20, rng) * 2 * mottle
    col = base[None, None, :] * ((0.50 + 0.58 * diff) * mot)[..., None]
    col += spec[..., None] * 255.0
    # oclusion cerca del borde (la plastilina se oscurece donde toca la base)
    edge = np.clip(height / 0.22, 0, 1)
    col *= (0.70 + 0.30 * edge)[..., None]
    return np.clip(col, 0, 255)


def alpha_from(dfield, rng, size=S, rough=0.020):
    """Mascara con borde irregular + antialias."""
    m = ((dfield + rough * smooth_noise(size, 30, rng) * 2) < 1.0).astype(np.float32)
    img = Image.fromarray((m * 255).astype(np.uint8), 'L').filter(ImageFilter.GaussianBlur(1.1))
    return np.asarray(img).astype(np.float32) / 255.0


def contact_shadow(alpha, offset=(3, 5), blur=6, strength=0.32):
    img = Image.fromarray((alpha * 255).astype(np.uint8), 'L')
    img = img.filter(ImageFilter.GaussianBlur(blur))
    sh = np.zeros_like(alpha)
    a = np.asarray(img).astype(np.float32) / 255.0
    ox, oy = offset
    h, w = alpha.shape
    sh[max(0, oy):h, max(0, ox):w] = a[0:h - oy, 0:w - ox]
    return sh * strength


def compose(col, alpha, shadow, size=S):
    """RGBA final: sombra de contacto detras de la pieza."""
    out = np.zeros((*alpha.shape, 4), np.float32)
    sh_rgb = np.array([28, 18, 10], np.float32)
    # capa sombra
    out[..., :3] = sh_rgb[None, None, :]
    out[..., 3] = shadow * 255
    # pieza encima (alpha compositing)
    a = alpha[..., None]
    out_a = out[..., 3:4] / 255.0
    new_a = a + out_a * (1 - a)
    safe = np.maximum(new_a, 1e-5)
    out[..., :3] = (col * a + out[..., :3] * out_a * (1 - a)) / safe
    out[..., 3] = (new_a[..., 0]) * 255
    return np.clip(out, 0, 255).astype(np.uint8)


def save(arr, name):
    Image.fromarray(arr, 'RGBA').save(os.path.join(OUT, name))
    print("wrote", name)


def sphere_eye(canvas, ex, ey, er, pupil_dx, pupil_dy):
    """Ojo saltón pintado sobre el RGBA (canvas HxWx4 float)."""
    size = canvas.shape[0]
    x, y = coords(size)
    nx = (x - ex) / er
    ny = (y - ey) / er
    rho = np.hypot(nx, ny)
    inside = rho < 1.0
    # esfera blanca con sombreado
    light = np.clip(1.0 - 0.45 * ((nx + 0.45) ** 2 + (ny + 0.45) ** 2), 0.55, 1.0)
    white = np.dstack([245 * light, 242 * light, 232 * light])
    aa = np.clip((1.0 - rho) * er, 0, 1)  # antialias 1px
    m = (inside * aa)[..., None]
    canvas[..., :3] = np.where(m > 0, white * m + canvas[..., :3] * (1 - m), canvas[..., :3])
    canvas[..., 3] = np.maximum(canvas[..., 3], inside * aa * 255)
    # anillo de contacto (plastilina alrededor del ojo)
    ring = np.clip(1.0 - np.abs(rho - 0.97) * er * 0.8, 0, 1) * 0.35
    canvas[..., :3] *= (1 - ring)[..., None] * 0 + (1 - ring * 0.5)[..., None]
    # pupila
    px, py = ex + pupil_dx, ey + pupil_dy
    prho = np.hypot(x - px, y - py) / (er * 0.44)
    paa = np.clip((1.0 - prho) * er * 0.44, 0, 1)
    pm = ((prho < 1.0) * paa)[..., None]
    dark = np.dstack([np.full_like(x, 24), np.full_like(x, 20), np.full_like(x, 18)])
    canvas[..., :3] = dark * pm + canvas[..., :3] * (1 - pm)
    # brillito
    gx_, gy_ = px - er * 0.16, py - er * 0.16
    grho = np.hypot(x - gx_, y - gy_) / (er * 0.13)
    gm = ((grho < 1.0) * np.clip((1 - grho) * 3, 0, 1))[..., None]
    canvas[..., :3] = np.array([255, 255, 250])[None, None, :] * gm + canvas[..., :3] * (1 - gm)


# ---------- paleta ----------
GREEN = (106, 168, 66)       # cuerpo viborita
GREEN_HEAD = (118, 182, 70)  # cabeza apenas mas viva
RED = (196, 52, 44)          # manzana
LEAF = (94, 148, 58)
STEM = (98, 62, 36)
TONGUE = (208, 74, 84)

# ---------- piezas ----------

def make_body(frame):
    rng_shape = np.random.default_rng(101)  # forma base compartida
    rng = np.random.default_rng(200 + frame)
    ks = [2, 3, 5]
    phases = [(k, rng_shape.uniform(0, 6.28) + frame * 0.38) for k in ks]
    amps = [rng_shape.uniform(0.02, 0.05) / (i + 1) * 3 for i in range(len(ks))]
    d = blob_distance(S, 128, 128, 86, phases, amps)
    h = dome_height(d, flat=0.5)
    # marca de pulgar en el centro
    x, y = coords(S)
    tx, ty = 128 + rng.uniform(-10, 10), 128 + rng.uniform(-10, 10)
    dent_d2 = (x - tx) ** 2 + (y - ty) ** 2
    h -= 0.55 * np.exp(-(dent_d2 / (2 * 23 ** 2)))
    # anillo de plastilina desplazada alrededor de la huella
    h += 0.14 * np.exp(-((np.sqrt(dent_d2) - 34) ** 2) / (2 * 9 ** 2))
    h = np.clip(h, 0, None)
    h = clay_surface(h, rng)
    col = shade(h, GREEN, rng)
    a = alpha_from(d, rng)
    return compose(col, a, contact_shadow(a))


def make_head(frame):
    rng_shape = np.random.default_rng(303)
    rng = np.random.default_rng(400 + frame)
    ks = [2, 3, 4]
    phases = [(k, rng_shape.uniform(0, 6.28) + frame * 0.3) for k in ks]
    amps = [0.035, 0.022, 0.014]
    # cabeza alargada mirando a +x
    d = blob_distance(S, 114, 128, 82, phases, amps, stretch=(1.18, 0.98))
    h = dome_height(d, flat=0.5)
    h = clay_surface(h, rng, lumps=0.12)
    col = shade(h, GREEN_HEAD, rng)
    a = alpha_from(d, rng)
    canvas = compose(col, a, contact_shadow(a)).astype(np.float32)

    # lengua (detras del borde frontal, sobresale a la derecha)
    tongue = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    td = ImageDraw.Draw(tongue)
    ty = 128 + [-5, 0, 5][frame - 1]
    fx = 200
    td.line([(fx - 20, 128), (fx + 34, ty)], fill=(*TONGUE, 255), width=14)
    td.line([(fx + 32, ty), (fx + 54, ty - 14)], fill=(*TONGUE, 255), width=9)
    td.line([(fx + 32, ty), (fx + 53, ty + 13)], fill=(*TONGUE, 255), width=9)
    tongue = tongue.filter(ImageFilter.GaussianBlur(0.6))
    tg = np.asarray(tongue).astype(np.float32)
    # componer lengua DEBAJO de la cabeza: solo donde la cabeza no cubre
    behind = (a < 0.5)[..., None]
    t_a = (tg[..., 3:4] / 255.0) * behind
    canvas[..., :3] = tg[..., :3] * t_a + canvas[..., :3] * (1 - t_a)
    canvas[..., 3] = np.maximum(canvas[..., 3], (t_a[..., 0]) * 255)

    # ojos salton es arriba, hacia el frente; pupilas bailan por frame
    rng_p = np.random.default_rng(500 + frame)
    pdx, pdy = rng_p.uniform(-3.5, 3.5, 2)
    sphere_eye(canvas, 148, 92, 26, 5 + pdx, 2 + pdy)
    sphere_eye(canvas, 148, 164, 26, 5 + pdx * 0.7, -2 + pdy * 0.7)

    # narinas
    x, y = coords(S)
    for ny_ in (110, 146):
        nd = np.hypot(x - 194, y - ny_) / 6.0
        nm = ((nd < 1) * np.clip((1 - nd) * 3, 0, 1))[..., None] * 0.5
        canvas[..., :3] *= (1 - nm)
    return np.clip(canvas, 0, 255).astype(np.uint8)


def make_tail(frame):
    rng = np.random.default_rng(600 + frame)
    x, y = coords(S)
    # espina curva: gruesa a la derecha (se une al cuerpo), punta fina a la izquierda
    t = np.linspace(0, 1, 90).astype(np.float32)
    bend = [9, -2, -10][frame - 1]
    px = 224 - t * 190
    py = 128 + bend * np.sin(np.pi * t) + 5 * np.sin(2 * np.pi * t + frame)
    pr = 60 * (1 - t) ** 0.8 + 7
    field = np.full((S, S), 1e9, np.float32)
    for i in range(len(t)):
        dist = np.hypot(x - px[i], y - py[i]) / pr[i]
        field = np.minimum(field, dist)
    h = dome_height(np.clip(field, 0, None), flat=0.55)
    h = clay_surface(h, rng, lumps=0.13, ridges=0.04)
    col = shade(h, GREEN, rng)
    a = alpha_from(field, rng, rough=0.025)
    return compose(col, a, contact_shadow(a))


def make_apple(frame):
    rng = np.random.default_rng(700 + frame)
    squash = [1.0, 1.045, 0.965][frame - 1]
    phases = [(2, 0.7 + frame * 0.3), (3, 2.1 + frame * 0.25)]
    amps = [0.03, 0.02]
    d = blob_distance(S, 128, 140, 82, phases, amps, stretch=(squash, 1.0 / squash))
    h = dome_height(d, flat=0.5)
    x, y = coords(S)
    # hendidura superior donde va el tallo
    h -= 0.45 * np.exp(-(((x - 128) ** 2 + (y - 66) ** 2) / (2 * 17 ** 2)))
    h = np.clip(h, 0, None)
    h = clay_surface(h, rng, lumps=0.10, ridges=0.035)
    col = shade(h, RED, rng, spec_amt=0.22)
    a = alpha_from(d, rng)
    canvas = compose(col, a, contact_shadow(a)).astype(np.float32)

    # tallo
    layer = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    tilt = [-4, 0, 5][frame - 1]
    ld.line([(128, 74), (128 + 10 + tilt, 30)], fill=(*STEM, 255), width=11)
    # hoja
    leaf = Image.new('RGBA', (90, 54), (0, 0, 0, 0))
    lf = ImageDraw.Draw(leaf)
    lf.ellipse([4, 10, 84, 46], fill=(*LEAF, 255))
    lf.line([(10, 28), (80, 28)], fill=(70, 112, 40, 255), width=3)
    leaf = leaf.rotate(-28 + frame * 6, expand=True, resample=Image.BICUBIC)
    layer.alpha_composite(leaf, (128 + tilt, 12))
    layer = layer.filter(ImageFilter.GaussianBlur(0.5))
    lg = np.asarray(layer).astype(np.float32)
    l_a = lg[..., 3:4] / 255.0
    # sombreado simple en la capa (mas oscuro abajo)
    grad = np.clip((y - 10) / 70, 0, 1)[..., None] * 0.25
    lrgb = lg[..., :3] * (1 - grad)
    canvas[..., :3] = lrgb * l_a + canvas[..., :3] * (1 - l_a)
    canvas[..., 3] = np.maximum(canvas[..., 3], lg[..., 3])
    return np.clip(canvas, 0, 255).astype(np.uint8)


# ============================================================
# Assets de UI en plastilina (paneles, botones pildora, iconos)
# ============================================================

def rrect_sdf(w, h, rad, margin=12):
    """SDF de rectangulo redondeado centrado (negativo adentro)."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    hw, hh = w / 2.0 - margin, h / 2.0 - margin
    qx = np.abs(x - w / 2.0) - (hw - rad)
    qy = np.abs(y - h / 2.0) - (hh - rad)
    return (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0))
            + np.minimum(np.maximum(qx, qy), 0) - rad)


def alpha_from_sdf(sdf, rng, size, rough_px=2.2):
    m = ((sdf + rough_px * smooth_noise(size, 30, rng) * 2) < 0).astype(np.float32)
    img = Image.fromarray((m * 255).astype(np.uint8), 'L').filter(ImageFilter.GaussianBlur(1.1))
    return np.asarray(img).astype(np.float32) / 255.0


def make_slab(w, h, rad, color, fname, seed, bevel=18, lumps=0.08):
    """Placa de plastilina redondeada (paneles y botones pildora)."""
    rng = np.random.default_rng(seed)
    sdf = rrect_sdf(w, h, rad)
    hgt = np.clip(-sdf / bevel, 0, 1) ** 0.55
    hgt = clay_surface(hgt, rng, size=(w, h), lumps=lumps, ridges=0.012)
    col = shade(hgt, color, rng, size=(w, h))
    a = alpha_from_sdf(sdf, rng, (w, h))
    save(compose(col, a, contact_shadow(a, offset=(3, 4), blur=5, strength=0.30)), fname)


def icon_mask(draw_fn, size=96):
    img = Image.new('L', (size, size), 0)
    d = ImageDraw.Draw(img)
    draw_fn(d)
    img = img.filter(ImageFilter.GaussianBlur(1.4))
    return np.asarray(img).astype(np.float32) / 255.0


def make_round_button(draw_fn, color, fname, seed, size=96, radius=38):
    """Boton circular de plastilina con el simbolo hundido."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    sdf = np.hypot(x - size / 2.0, y - size / 2.0) - radius
    hgt = np.clip(-sdf / 11.0, 0, 1) ** 0.55
    hgt = clay_surface(hgt, rng, size=size, lumps=0.05, ridges=0.010)
    hgt = np.clip(hgt - icon_mask(draw_fn, size) * 0.38, 0, None)
    col = shade(hgt, color, rng, size=size)
    a = alpha_from_sdf(sdf, rng, size, rough_px=1.6)
    save(compose(col, a, contact_shadow(a, offset=(2, 3), blur=4, strength=0.30)), fname)


TERRACOTTA = (198, 90, 56)
TAN = (219, 186, 142)


def sym_speaker(d):
    d.polygon([(24, 38), (36, 38), (50, 26), (50, 70), (36, 58), (24, 58)], fill=255)
    d.arc([54, 30, 72, 66], -55, 55, fill=255, width=5)
    d.arc([60, 22, 84, 74], -55, 55, fill=255, width=5)


def sym_speaker_off(d):
    d.polygon([(24, 38), (36, 38), (50, 26), (50, 70), (36, 58), (24, 58)], fill=255)
    d.line([(58, 36), (78, 60)], fill=255, width=7)
    d.line([(78, 36), (58, 60)], fill=255, width=7)


def sym_note(d):
    d.ellipse([28, 54, 48, 70], fill=255)
    d.line([(46, 26), (46, 60)], fill=255, width=6)
    d.line([(46, 28), (66, 38)], fill=255, width=7)


def sym_note_off(d):
    sym_note(d)
    d.line([(24, 20), (76, 76)], fill=255, width=7)


def sym_pause(d):
    d.rectangle([32, 28, 43, 68], fill=255)
    d.rectangle([53, 28, 64, 68], fill=255)


def sym_play(d):
    d.polygon([(36, 26), (36, 70), (70, 48)], fill=255)


def make_ui_assets():
    os.makedirs(os.path.join(OUT, 'ui'), exist_ok=True)
    make_slab(512, 384, 46, TAN, 'ui/ui_panel.png', seed=11, bevel=20, lumps=0.10)
    make_slab(256, 96, 40, TERRACOTTA, 'ui/ui_pill.png', seed=12, bevel=14)
    make_slab(256, 96, 40, (222, 108, 70), 'ui/ui_pill_hover.png', seed=13, bevel=14)
    make_slab(256, 96, 40, (160, 68, 40), 'ui/ui_pill_pressed.png', seed=14, bevel=8)
    make_slab(256, 96, 40, TAN, 'ui/ui_pill_tan.png', seed=15, bevel=14)
    make_round_button(sym_pause, TERRACOTTA, 'ui/btn_pause.png', seed=21)
    make_round_button(sym_play, TERRACOTTA, 'ui/btn_play.png', seed=22)
    make_round_button(sym_speaker, TERRACOTTA, 'ui/btn_sound_on.png', seed=23)
    make_round_button(sym_speaker_off, (150, 120, 95), 'ui/btn_sound_off.png', seed=24)
    make_round_button(sym_note, TERRACOTTA, 'ui/btn_music_on.png', seed=25)
    make_round_button(sym_note_off, (150, 120, 95), 'ui/btn_music_off.png', seed=26)


# ============================================================
# Texto de plastilina (letras con relieve, colores alternados)
# ============================================================

FONT_PATH = r"C:\Windows\Fonts\comicbd.ttf"
# paleta claymation para titulos multicolor
TEXT_PALETTE = [(106, 168, 66), (198, 90, 56), (214, 168, 60), (176, 70, 60)]
BROWN = (110, 76, 44)
CREAM = (238, 224, 198)


def clay_text(text, fname, font_px, colors, seed=0):
    """Renderiza texto como letras de plastilina con relieve y sombra."""
    font = ImageFont.truetype(FONT_PATH, font_px)
    rng = np.random.default_rng(seed)
    pad = int(font_px * 0.35)
    widths = [font.getlength(ch) for ch in text]
    W = int(sum(widths)) + pad * 2
    asc, desc = font.getmetrics()
    H = asc + desc + pad * 2

    letters = np.zeros((H, W, 4), np.float32)   # letras acumuladas (alpha over)
    shadows = np.zeros((H, W), np.float32)      # sombras acumuladas (max)
    blur_px = max(2.0, font_px * 0.045)
    x = float(pad)
    ci = 0
    for i, ch in enumerate(text):
        if ch != ' ':
            img = Image.new('L', (W, H), 0)
            d = ImageDraw.Draw(img)
            dy = rng.uniform(-font_px * 0.05, font_px * 0.05)
            d.text((x, pad + dy), ch, font=font, fill=255)
            mask = np.asarray(img).astype(np.float32) / 255.0
            mb = np.asarray(Image.fromarray((mask * 255).astype(np.uint8))
                            .filter(ImageFilter.GaussianBlur(blur_px))).astype(np.float32) / 255.0
            # bisel redondeado desde el blur del glifo
            hgt = np.clip((mb - 0.22) / 0.62, 0, 1) ** 0.6
            hgt = clay_surface(hgt, rng, size=(W, H), lumps=0.06, ridges=0.012)
            col = shade(hgt, colors[ci % len(colors)], rng, size=(W, H))
            rough = 0.06 * smooth_noise((W, H), 40, rng) * 2
            a = np.clip((mb + rough - 0.30) / 0.10, 0, 1)
            shadows = np.maximum(shadows, contact_shadow(a, offset=(2, 3), blur=3, strength=0.32))
            # componer letra sobre lo acumulado
            af = a[..., None]
            prev_a = letters[..., 3:4] / 255.0
            new_a = af + prev_a * (1 - af)
            safe = np.maximum(new_a, 1e-5)
            letters[..., :3] = (col * af + letters[..., :3] * prev_a * (1 - af)) / safe
            letters[..., 3] = new_a[..., 0] * 255
            ci += 1
        x += widths[i]

    out = compose(letters[..., :3], letters[..., 3] / 255.0, shadows)
    # recorte horizontal al contenido
    cols = np.where(out[..., 3].max(axis=0) > 3)[0]
    if len(cols):
        x0, x1 = max(0, cols[0] - 8), min(W, cols[-1] + 9)
        out = out[:, x0:x1]
    save(out, fname)


def make_text_assets():
    os.makedirs(os.path.join(OUT, 'ui'), exist_ok=True)
    clay_text("VIBORITA", 'ui/txt_viborita.png', 130, TEXT_PALETTE, seed=31)
    clay_text("CLAYMATION", 'ui/txt_claymation.png', 90, TEXT_PALETTE[1:] + TEXT_PALETTE[:1], seed=32)
    clay_text("FIN DEL JUEGO", 'ui/txt_fin_del_juego.png', 110, TEXT_PALETTE, seed=33)
    clay_text("PAUSA", 'ui/txt_pausa.png', 120, TEXT_PALETTE, seed=34)
    clay_text("JUGAR", 'ui/txt_jugar.png', 90, [CREAM], seed=35)
    clay_text("VOLVER A JUGAR", 'ui/txt_volver_a_jugar.png', 80, [CREAM], seed=36)
    clay_text("RECORD:", 'ui/txt_record.png', 70, [BROWN], seed=37)
    clay_text("PUNTAJE:", 'ui/txt_puntaje.png', 70, [BROWN], seed=38)
    clay_text("MEJOR PUNTAJE:", 'ui/txt_mejor_puntaje.png', 60, [BROWN], seed=39)
    for n in range(10):
        clay_text(str(n), 'ui/digit_%d.png' % n, 80, [TERRACOTTA], seed=40 + n)


def make_background():
    W, H = 1280, 960
    rng = np.random.default_rng(900)
    base = np.array([172, 138, 98], np.float32)  # tabla de plastilina tostada

    def noise2(cells):
        lo = rng.random((int(cells * H / W) + 1, cells)).astype(np.float32)
        img = Image.fromarray((lo * 255).astype(np.uint8), 'L').resize((W, H), Image.BICUBIC)
        return np.asarray(img).astype(np.float32) / 255.0 - 0.5

    mod = 1.0 + 0.075 * noise2(7) + 0.045 * noise2(36) + 0.025 * noise2(110)
    col = base[None, None, :] * mod[..., None]

    # damero sutil (celdas de 64)
    yy, xx = np.mgrid[0:H, 0:W]
    checker = ((xx // 64 + yy // 64) % 2).astype(np.float32)
    col *= (0.988 + 0.024 * checker)[..., None]

    # lineas de grilla "marcadas" en la plastilina
    lines = np.zeros((H, W), np.float32)
    lines[:, ::64] = 1.0
    lines[::64, :] = 1.0
    lines_img = Image.fromarray((lines * 255).astype(np.uint8), 'L').filter(ImageFilter.GaussianBlur(1.4))
    lines = np.asarray(lines_img).astype(np.float32) / 255.0
    col *= (1 - 0.10 * lines)[..., None]

    # vineta
    dx = (xx - W / 2) / (W / 2)
    dy = (yy - H / 2) / (H / 2)
    dist = np.sqrt(dx ** 2 + dy ** 2)
    vig = np.clip((dist - 0.62) / 0.55, 0, 1) ** 1.5
    col *= (1 - 0.22 * vig)[..., None]

    Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), 'RGB').save(os.path.join(OUT, 'clay_background.png'))
    print('wrote clay_background.png')


def make_paper_grain():
    rng = np.random.default_rng(950)
    g = 128 + rng.normal(0, 27, (512, 512)).astype(np.float32)
    img = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8), 'L').filter(ImageFilter.GaussianBlur(0.6))
    img.convert('RGB').save(os.path.join(OUT, 'paper_grain.png'))
    print('wrote paper_grain.png')


if __name__ == '__main__':
    for f in (1, 2, 3):
        save(make_body(f), f'clay_body_{f}.png')
        save(make_head(f), f'clay_head_{f}.png')
        save(make_tail(f), f'clay_tail_{f}.png')
        save(make_apple(f), f'clay_apple_{f}.png')
    make_background()
    make_paper_grain()
    make_ui_assets()
    make_text_assets()
    print('done')
