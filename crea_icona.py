# Icona di Via Lattea 3D: la Via Lattea (spirale barrata) vista inclinata, con il pin d'oro del Sole,
# su fondo nero caldo, angoli arrotondati. © 2026 Edoardo Battistel
import math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 2048                       # si disegna grande e si riduce: bordi morbidi
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- fondo
y, x = np.mgrid[0:S, 0:S].astype(np.float32)
r = np.hypot(x - S * 0.5, y - S * 0.47) / (S * 0.72)
c0, c1 = np.array([46, 34, 22]), np.array([5, 5, 6])        # nero caldo (bruno) al centro, nero ai bordi
t = np.clip(r, 0, 1)[..., None] ** 1.2
fondo = (c0 * (1 - t) + c1 * t).astype(np.float32)
# stelline
for _ in range(300):
    sx, sy = rng.uniform(0, S, 2)
    b = rng.uniform(60, 230) * (1 if rng.random() > 0.12 else 1.3)
    rr = rng.uniform(1.5, 4.5)
    yy, xx = int(sy), int(sx)
    y0, y1, x0, x1 = max(0, yy - 8), min(S, yy + 9), max(0, xx - 8), min(S, xx + 9)
    g = np.exp(-((x[y0:y1, x0:x1] - sx) ** 2 + (y[y0:y1, x0:x1] - sy) ** 2) / (2 * rr ** 2))
    fondo[y0:y1, x0:x1] += g[..., None] * b * np.array([0.85, 0.92, 1.0])

# ---------------------------------------------------------------- galassia (come nella pagina 3D)
R0 = 260.0
PASSO = math.tan(math.radians(12))
def braccio(j, rr):
    phi = (math.pi / 2) * j - np.log(rr / (0.805 * R0)) / PASSO
    return rr * np.cos(phi), -rr * np.sin(phi)

pts, col, siz = [], [], []
def agg(px, pz, c, s):
    pts.append(np.stack([px, pz], 1)); col.append(np.broadcast_to(np.array(c, np.float32), (len(px), 3))); siz.append(np.full(len(px), s))
n = 60000
a = rng.normal(0, 50, n); b2 = rng.normal(0, 18, n); ang = math.radians(27)
agg(a * math.cos(ang) + b2 * math.sin(ang), -a * math.sin(ang) + b2 * math.cos(ang), [1.0, 0.80, 0.52], 1.0)
rr = np.abs(rng.normal(0, 16, 30000)); tt = rng.uniform(0, 2 * math.pi, 30000)
agg(rr * np.cos(tt), rr * np.sin(tt), [1.0, 0.78, 0.45], 1.3)
rr = -95 * np.log(1 - rng.uniform(0, 0.995, 70000)); tt = rng.uniform(0, 2 * math.pi, 70000)
agg(rr * np.cos(tt), rr * np.sin(tt), [0.55, 0.55, 0.6], 0.35)
for j, peso in ((0, 0.8), (1, 1.2), (2, 0.8), (3, 1.2)):
    m = int(60000 * peso)
    rr = 95 + rng.uniform(0, 1, m) ** 0.8 * 440
    bx, bz = braccio(j, rr)
    lar = 9 + 0.035 * rr
    bx = bx + rng.normal(0, 1, m) * lar; bz = bz + rng.normal(0, 1, m) * lar
    reg = rng.random(m) < 0.07
    agg(bx[~reg], bz[~reg], [0.45, 0.76, 1.0], 1.15)
    agg(bx[reg], bz[reg], [1.0, 0.25, 0.6], 4.0)
P = np.concatenate(pts); C = np.concatenate(col); W = np.concatenate(siz)

# vista: rotazione nel piano e inclinazione (un po' dall'alto, come la vista iniziale)
rot = math.radians(-35); inc = math.radians(58)
X = P[:, 0] * math.cos(rot) - P[:, 1] * math.sin(rot)
Z = P[:, 0] * math.sin(rot) + P[:, 1] * math.cos(rot)
scala = S * 0.97 / (2 * 560)
cx, cy = S * 0.5, S * 0.53
U = cx + X * scala
V = cy + Z * math.cos(inc) * scala

# densità -> luce: più livelli di sfocatura (bagliore) + dettaglio
den = np.zeros((S, S, 3), np.float32)
ui = np.clip(U.astype(int), 0, S - 1); vi = np.clip(V.astype(int), 0, S - 1)
for k in range(3):
    np.add.at(den[..., k], (vi, ui), C[:, k] * W)
def sfoca(a, s):
    """Sfocatura gaussiana con la FFT (canale per canale)."""
    fy = np.fft.fftfreq(S)[:, None]; fx = np.fft.rfftfreq(S)[None, :]
    k = np.exp(-2 * (math.pi * s) ** 2 * (fx ** 2 + fy ** 2))
    return np.stack([np.fft.irfft2(np.fft.rfft2(a[..., c]) * k, s=(S, S)) for c in range(3)], -1).astype(np.float32)
fine = sfoca(den, 2.2)
medio = sfoca(den, 9)
largo = sfoca(den, 40)
luce = fine * 1.4 + medio * 0.8 + largo * 1.1
# stretch asinh sull'intensità conservando i rapporti tra i colori (come Lupton): il nucleo resta dorato
I = luce.mean(-1, keepdims=True) + 1e-9
ATT = 8.0 / np.percentile(I[I > 1e-6], 90)          # dove comincia la compressione (i bracci)
RIF = np.percentile(I, 99.95)                          # il nucleo: arriva quasi al massimo
f = np.arcsinh(ATT * I) / np.arcsinh(ATT * RIF) / I    # asinh sull'intensità, colori conservati
gal = np.clip(luce * f, 0, 1.0)
lum = gal.mean(-1, keepdims=True)
gal = np.clip(lum + (gal - lum) * 1.35, 0, 1) * 255      # colori più saturi
alfa = np.clip(gal.max(-1, keepdims=True) / 255 * 1.8, 0, 1)    # la galassia copra il fondo: i bracci restano azzurri
img = fondo * (1 - alfa) + gal
img = np.clip(img, 0, 255)

# ---------------------------------------------------------------- pin d'oro del Sole (braccio di Orione)
sx_, sz_ = R0, 0.0
SX = cx + (sx_ * math.cos(rot) - sz_ * math.sin(rot)) * scala
SY = cy + (sx_ * math.sin(rot) + sz_ * math.cos(rot)) * math.cos(inc) * scala
pil = Image.fromarray(img.astype(np.uint8)).convert("RGBA")
alone = Image.new("RGBA", (S, S), (0, 0, 0, 0))
da = ImageDraw.Draw(alone)
oro = (255, 211, 107)
da.ellipse([SX - 70, SY - 70, SX + 70, SY + 70], fill=(255, 200, 90, 120))
alone = alone.filter(ImageFilter.GaussianBlur(28))
pil = Image.alpha_composite(pil, alone)
d = ImageDraw.Draw(pil)
testa_y = SY - 330
d.line([SX, SY - 34, SX, testa_y + 70], fill=oro + (255,), width=20)              # stelo
d.ellipse([SX - 40, SY - 40, SX + 40, SY + 40], outline=oro + (255,), width=16)  # anello sull'oggetto
d.ellipse([SX - 12, SY - 12, SX + 12, SY + 12], fill=(255, 245, 210, 255))
d.ellipse([SX - 112, testa_y - 112, SX + 112, testa_y + 112], fill=(30, 22, 8, 255), outline=oro + (255,), width=18)   # testa del pin
# piccolo Sole dentro la testa
sole = Image.new("RGBA", (S, S), (0, 0, 0, 0)); ds = ImageDraw.Draw(sole)
for k in range(12):
    a_ = k * math.pi / 6
    ds.line([SX + 60 * math.cos(a_), testa_y + 60 * math.sin(a_), SX + 88 * math.cos(a_), testa_y + 88 * math.sin(a_)],
            fill=(255, 205, 80, 255), width=12)
ds.ellipse([SX - 46, testa_y - 46, SX + 46, testa_y + 46], fill=(255, 214, 90, 255))
pil = Image.alpha_composite(pil, sole)

# ---------------------------------------------------------------- angoli arrotondati e bordo
maschera = Image.new("L", (S, S), 0)
ImageDraw.Draw(maschera).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.19), fill=255)
fin = Image.new("RGBA", (S, S), (0, 0, 0, 0))
fin.paste(pil, (0, 0), maschera)
bordo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(bordo).rounded_rectangle([6, 6, S - 7, S - 7], radius=int(S * 0.19) - 6, outline=(255, 211, 107, 60), width=10)
fin = Image.alpha_composite(fin, bordo)

out = sys.argv[1] if len(sys.argv) > 1 else "."
i512 = fin.resize((512, 512), Image.LANCZOS)
i512.save(f"{out}/via_lattea.png", optimize=True)
fin.resize((256, 256), Image.LANCZOS).save(f"{out}/icona.png", optimize=True)
i512.save(f"{out}/via_lattea.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("ok")
