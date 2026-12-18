"""Reel "portada en 3D": tira/zoom de la portada de un libro + gancho + cierre.
Imita el formato que María monta a mano en Blender, para poder generarlo
automáticamente dándole solo la portada y los textos.

Uso:
    python3 cover_reveal.py portada.png "GANCHO LINEA 1" "GANCHO LINEA 2" \
        "TITULO LINEA 1" "TITULO LINEA 2" "subtitulo" "info (edad/Amazon)" salida.mp4

Sin audio (se añade a mano en la app con un sonido en tendencia).
"""
import sys, os, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 24
DUR = 6.0
HERE = os.path.dirname(os.path.abspath(__file__))
FB = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
FM = '/usr/share/fonts/truetype/google-fonts/Poppins-Medium.ttf'
if not os.path.exists(FM): FM = FB
GOLD, CREAM = (240, 196, 80), (255, 247, 232)

def F(p, s): return ImageFont.truetype(p, s)
def ease_io(t): t = min(max(t, 0), 1); return t * t * (3 - 2 * t)
def ease_out_back(t, s=1.4):
    t = min(max(t, 0), 1) - 1; return t * t * ((s + 1) * t + s) + 1

def dominant_dark_bg(cover):
    small = cover.convert('RGB').resize((24, 24))
    arr = np.array(small).reshape(-1, 3).astype(float)
    avg = arr.mean(0)
    # oscurecer bastante para que el texto crema/dorado resalte encima
    dark = (avg * 0.28).astype(int)
    return tuple(int(c) for c in dark)

def background(color):
    top = np.array(color) * 0.6
    bot = np.array(color)
    y = np.linspace(0, 1, H)[:, None, None]
    g = (top[None, None, :] * (1 - y) + bot[None, None, :] * y).repeat(W, 1).astype(np.uint8)
    im = Image.fromarray(g, 'RGB')
    d = ImageDraw.Draw(im)
    import random
    rnd = random.Random(3)
    for _ in range(130):
        x, yy, r = rnd.randint(0, W), rnd.randint(0, H), rnd.choice([1, 1, 2, 2, 3])
        c = rnd.randint(170, 255)
        d.ellipse((x - r, yy - r, x + r, yy + r), fill=(c, c, int(c * .9)))
    return im

def ctext(d, y, s, f, fill, shadow=True):
    w = d.textlength(s, font=f)
    if shadow: d.text(((W - w) / 2 + 4, y + 5), s, font=f, fill=(0, 0, 0))
    d.text(((W - w) / 2, y), s, font=f, fill=fill)

def wrap(d, s, f, maxw):
    out, cur = [], ''
    for w in s.split():
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else: out.append(cur); cur = w
    return out + [cur]

def perspective_coeffs(src, dst):
    # src/dst: 4 puntos (x,y) -> matriz para Image.transform(PERSPECTIVE)
    import numpy as np
    A = []
    for (x, y), (X, Y) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -X * x, -X * y])
        A.append([0, 0, 0, x, y, 1, -Y * x, -Y * y])
    A = np.array(A); B = np.array([p for pt in src for p in pt])
    res = np.linalg.solve(A, B)
    return res

def tilted_cover(cover, scale, tilt):
    """cover a tamaño `scale` (0-1 del ancho objetivo), con un tilt 3D que va
    de `tilt` (0=plano, 1=muy inclinado) a 0."""
    tw = int(640 * scale); th = int(cover.height * tw / cover.width)
    im = cover.resize((tw, th), Image.LANCZOS).convert('RGBA')
    if tilt <= 0.01:
        return im
    # empuja la esquina superior-izquierda hacia dentro/atrás para dar profundidad
    dx = int(tw * 0.22 * tilt)
    src = [(0, 0), (tw, 0), (tw, th), (0, th)]
    dst = [(dx, int(th * 0.06 * tilt)), (tw, 0), (tw, th), (dx, th - int(th * 0.06 * tilt))]
    coeffs = perspective_coeffs(src, dst)
    canvas = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    warped = im.transform((tw, th), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    canvas.alpha_composite(warped)
    return canvas

def render(cover_path, hook1, hook2, title1, title2, subtitle, info, out):
    cover = Image.open(cover_path).convert('RGB')
    bg_color = dominant_dark_bg(cover)
    BG = background(bg_color)
    fh, finfo, ftitle, fsub = F(FB, 92), F(FM, 44), F(FB, 70), F(FM, 40)

    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                          '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out],
                         stdin=subprocess.PIPE)
    N = int(DUR * FPS)
    T_HOOK, T_REVEAL, T_HOLD = 1.2, 2.2, 2.6  # 1.2 + 2.2 + 2.6 = 6.0
    for k in range(N):
        t = k / FPS
        fr = BG.copy().convert('RGBA'); d = ImageDraw.Draw(fr)
        # gancho arriba, aparece ya en el frame 0 (sin portada/logo antes)
        s_hook = ease_out_back(t / .45)
        L = Image.new('RGBA', (W, 320), (0, 0, 0, 0)); ld = ImageDraw.Draw(L)
        ctext(ld, 20, hook1, fh, GOLD); ctext(ld, 130, hook2, fh, GOLD)
        if s_hook > 0.01:
            L2 = L.resize((max(1, int(W * s_hook)), max(1, int(320 * s_hook))))
            fr.alpha_composite(L2, (int((W - L2.width) / 2), 150))

        rt = t - T_HOOK
        if rt < 0:
            scale, tilt, cy = 0.78, 1.0, 950
        elif rt < T_REVEAL:
            a = ease_io(rt / T_REVEAL)
            scale = 0.78 + 0.30 * a; tilt = 1.0 - a; cy = 950 - 30 * a
        else:
            scale, tilt, cy = 1.08, 0.0, 920

        cov = tilted_cover(cover, scale, tilt)
        fr.alpha_composite(cov, (int((W - cov.width) / 2), int(cy - cov.height / 2)))

        if rt >= T_REVEAL:
            ht = rt - T_REVEAL
            a2 = ease_out_back(ht / .4)
            yb = int(cy + cov.height / 2 + 40)
            L2 = Image.new('RGBA', (W, 420), (0, 0, 0, 0)); ld2 = ImageDraw.Draw(L2)
            ctext(ld2, 0, title1, ftitle, CREAM); ctext(ld2, 80, title2, ftitle, CREAM)
            ctext(ld2, 170, subtitle, fsub, GOLD, False)
            ld2.rounded_rectangle((100, 250, 980, 340), 44, fill=GOLD)
            ctext(ld2, 270, info, finfo, (40, 24, 14), False)
            if a2 > 0.01:
                Ls = L2.resize((max(1, int(W * a2)), max(1, int(420 * a2))))
                fr.alpha_composite(Ls, (int((W - Ls.width) / 2), yb))

        fr = fr.convert('RGB'); p.stdin.write(fr.tobytes())
    p.stdin.close(); assert p.wait() == 0

if __name__ == '__main__':
    a = sys.argv[1:]
    render(*a)
