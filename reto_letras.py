"""Reel animado: reto de letras desordenadas (1080x1920, 30 fps, con sonido).
Uso: python3 reto_letras.py PALABRA DESORDEN DIA PISTA salida.mp4 [imagen.png]
"""
import sys, math, random, subprocess, wave, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
SR = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
FB = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
FM = '/usr/share/fonts/truetype/google-fonts/Poppins-Medium.ttf'
if not os.path.exists(FM): FM = FB
NAVY1, NAVY2 = (14, 22, 52), (44, 28, 74)
GOLD, CREAM, RED = (240, 196, 80), (255, 247, 232), (196, 52, 44)

T_HOOK, T_PLAY, T_SOLVE, T_CTA = 1.6, 6.0, 2.4, 3.4
DUR = T_HOOK + T_PLAY + T_SOLVE + T_CTA

def F(p, s): return ImageFont.truetype(p, s)
def ease_out_back(t, s=1.7):
    t = min(max(t, 0), 1) - 1; return t * t * ((s + 1) * t + s) + 1
def ease_io(t):
    t = min(max(t, 0), 1); return t * t * (3 - 2 * t)

def background():
    y = np.linspace(0, 1, H)[:, None]
    a = np.array(NAVY1)[None, None, :]; b = np.array(NAVY2)[None, None, :]
    g = (a * (1 - y[..., None]) + b * y[..., None]).repeat(W, 1).astype(np.uint8)
    im = Image.fromarray(g, 'RGB'); d = ImageDraw.Draw(im)
    rnd = random.Random(7)
    for _ in range(140):
        x, yy, r = rnd.randint(0, W), rnd.randint(0, H), rnd.choice([1, 1, 2, 2, 3])
        c = rnd.randint(170, 255); d.ellipse((x - r, yy - r, x + r, yy + r), fill=(c, c, int(c * .9)))
    return im
BG = background()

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

def tile(ch, size, glow=False):
    pad = 30 if glow else 8
    im = Image.new('RGBA', (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if glow:
        g = Image.new('RGBA', im.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        gd.rounded_rectangle((pad - 10, pad - 10, pad + size + 10, pad + size + 10), 34, fill=(255, 210, 90, 170))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))
    d.rounded_rectangle((pad + 4, pad + 9, pad + size + 4, pad + size + 9), 26, fill=(0, 0, 0, 120))
    d.rounded_rectangle((pad, pad, pad + size, pad + size), 26, fill=GOLD + (255,))
    d.rounded_rectangle((pad + 6, pad + 6, pad + size - 6, pad + size // 2), 22, fill=(255, 224, 140, 255))
    f = F(FB, int(size * .62)); tw = d.textlength(ch, font=f)
    d.text((pad + (size - tw) / 2, pad + size * .12), ch, font=f, fill=(70, 30, 20))
    return im

def layout(n):
    size = min(150, int(960 / n) - 14); gap = 14
    total = n * size + (n - 1) * gap; x0 = (W - total) / 2
    return size, [x0 + i * (size + gap) for i in range(n)]

def render(word, scr, day, hint, out, img=None, hook='¿Tu peque lo resuelve en 5 segundos?',
           badge='RETO · {day}', book_lines=('El Elfo que Esperó', 'a los Reyes Magos'),
           subtitle='11 misiones del 26 al 5 de enero', keyword='ELFO', follow='Sígueme: un reto nuevo cada mañana'):
    word, scr = word.upper(), scr.upper()
    n = len(word); size, xs = layout(n); Y = 860
    # mapa: posición desordenada i -> posición final j
    used, target = set(), []
    for ch in scr:
        j = next(k for k in range(n) if word[k] == ch and k not in used); used.add(j); target.append(j)
    tiles = [tile(c, size) for c in scr]; tiles_g = [tile(c, size, True) for c in word]
    pic = None
    if img and os.path.exists(img):
        p = Image.open(img).convert('RGBA'); r = 440 / max(p.size)
        pic = p.resize((int(p.width * r), int(p.height * r)), Image.LANCZOS)
        m = Image.new('L', pic.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, *pic.size), 40, fill=255)
        pic.putalpha(m)
    fh, fs, fc, fsm = F(FB, 98), F(FM, 46), F(FB, 230), F(FB, 40)
    events = []
    N = int(DUR * FPS)
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out + '.v.mp4'], stdin=subprocess.PIPE)
    for k in range(N):
        t = k / FPS; fr = BG.copy().convert('RGBA'); d = ImageDraw.Draw(fr)
        # cabecera fija
        badge_t = badge.format(day=day)
        bw = d.textlength(badge_t, font=fsm) + 60
        d.rounded_rectangle(((W - bw) / 2, 150, (W + bw) / 2, 222), 36, fill=RED)
        ctext(d, 160, badge_t, fsm, CREAM, False)
        if t < T_HOOK:
            s = ease_out_back(t / .5)
            L = Image.new('RGBA', (W, 600), (0, 0, 0, 0)); ld = ImageDraw.Draw(L)
            lines = wrap(ld, hook, fh, 900)
            for i, ln in enumerate(lines): ctext(ld, 60 + i * 120, ln, fh, CREAM)
            if s > 0.01:
                L2 = L.resize((int(W * s), int(600 * s)), Image.BILINEAR)
                fr.alpha_composite(L2, (int((W - L2.width) / 2), int(700 - L2.height / 2)))
        else:
            tp = t - T_HOOK
            ctext(d, 420, 'Ordena las letras', fs, GOLD, False)
            ctext(d, 480, hint, fs, CREAM, False)
            solve_t = tp - T_PLAY
            for i in range(n):
                appear = ease_out_back((tp - i * .12) / .35)
                if appear <= 0: continue
                x0 = xs[i]; x1 = xs[target[i]]
                if solve_t > 0:
                    a = ease_io(solve_t / .8); x = x0 + (x1 - x0) * a
                    y = Y - math.sin(a * math.pi) * (90 if i % 2 else -90)
                    tl = tiles_g[target[i]] if a >= 1 else tiles[i]
                else:
                    x, y = x0, Y + math.sin(tp * 3 + i) * 6; tl = tiles[i]
                pad = (tl.width - size) // 2
                if appear < 1:
                    s = max(appear, .05); tl = tl.resize((int(tl.width * s), int(tl.height * s)))
                fr.alpha_composite(tl, (int(x + size / 2 - tl.width / 2), int(y + size / 2 - tl.height / 2)))
            if 0 <= tp < T_PLAY:
                left = 5 - int(max(0, tp - 1.0))
                cx, cy, R = W // 2, 1300, 150
                frac = 1 - min(max((tp - 1.0) / 5, 0), 1)
                d.ellipse((cx - R, cy - R, cx + R, cy + R), outline=(255, 255, 255, 60), width=16)
                d.arc((cx - R, cy - R, cx + R, cy + R), -90, -90 + 360 * frac, fill=GOLD, width=16)
                num = str(max(left, 0)) if tp >= 1.0 else '5'
                f2 = F(FB, 170); tw = d.textlength(num, font=f2); d.text((cx - tw / 2, cy - 120), num, font=f2, fill=CREAM)
            elif solve_t >= 0 and solve_t < T_SOLVE:
                if solve_t > .8:
                    s = ease_out_back((solve_t - .8) / .4)
                    L = Image.new('RGBA', (W, 200), (0, 0, 0, 0)); ld = ImageDraw.Draw(L)
                    ctext(ld, 20, '¡Muy bien!', F(FB, 110), GOLD)
                    L2 = L.resize((max(1, int(W * s)), max(1, int(200 * s))))
                    fr.alpha_composite(L2, (int((W - L2.width) / 2), int(1250 - L2.height / 2)))
                    rnd = random.Random(int(solve_t * 30))
                    for _ in range(40):
                        x = rnd.randint(80, W - 80); y = rnd.randint(600, 1500); r = rnd.randint(4, 10)
                        d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice([GOLD, CREAM, RED]) + (220,))
            if pic is not None and tp < T_PLAY + T_SOLVE:
                fr.alpha_composite(pic, ((W - pic.width) // 2, 1440))
            if solve_t >= T_SOLVE:
                c = solve_t - T_SOLVE; s = ease_out_back(c / .45)
                ov = Image.new('RGBA', (W, H), (10, 14, 40, int(255 * min(1, c / .25)))); fr.alpha_composite(ov)
                L = Image.new('RGBA', (W, 1500), (0, 0, 0, 0)); ld = ImageDraw.Draw(L)
                ctext(ld, 0, 'Este reto sale del libro', F(FM, 50), GOLD, False)
                if pic is not None:
                    big = pic.resize((int(pic.width * 1.25), int(pic.height * 1.25)))
                    L.alpha_composite(big, ((W - big.width) // 2, 90))
                    yb = 110 + big.height
                else: yb = 120
                ctext(ld, yb, book_lines[0], F(FB, 72), CREAM)
                ctext(ld, yb + 88, book_lines[1], F(FB, 72), CREAM)
                ctext(ld, yb + 190, subtitle, F(FM, 42), GOLD, False)
                ld.rounded_rectangle((140, yb + 280, 940, yb + 400), 60, fill=GOLD)
                ctext(ld, yb + 300, f'Comenta {keyword}', F(FB, 66), (70, 30, 20), False)
                ctext(ld, yb + 430, 'y te mando el enlace por privado', F(FM, 40), CREAM, False)
                ctext(ld, yb + 500, follow, F(FM, 38), GOLD, False)
                if s > .01:
                    L2 = L.resize((int(W * s), int(1500 * s)))
                    fr.alpha_composite(L2, (int((W - L2.width) / 2), int(980 - L2.height / 2)))
        fr = fr.convert('RGB'); p.stdin.write(fr.tobytes())
    p.stdin.close(); assert p.wait() == 0
    # eventos de sonido
    for i in range(n): events.append((T_HOOK + i * .12, 'pop'))
    for s in range(5): events.append((T_HOOK + 1.0 + s, 'tick'))
    events.append((T_HOOK + T_PLAY, 'whoosh')); events.append((T_HOOK + T_PLAY + .8, 'ding'))
    events.append((T_HOOK + T_PLAY + T_SOLVE, 'whoosh')); events.append((0.05, 'whoosh'))
    write_audio(events, out + '.wav')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out + '.v.mp4', '-i', out + '.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k',
                    '-shortest', '-movflags', '+faststart', out + '.tmp.mp4'], check=True)
    os.replace(out + '.tmp.mp4', out); os.remove(out + '.v.mp4'); os.remove(out + '.wav')

def write_audio(events, path):
    n = int(DUR * SR); a = np.zeros(n)
    t = np.arange(n) / SR
    # cama musical suave (arpegio pentatónico)
    notes = [523.25, 659.25, 783.99, 880.0, 783.99, 659.25]
    step = .25
    for i in range(int(DUR / step)):
        f = notes[i % len(notes)]; s = int(i * step * SR); L = int(.6 * SR)
        seg = t[:L]; env = np.exp(-seg * 5)
        e = min(n, s + L); a[s:e] += .05 * env[:e - s] * np.sin(2 * np.pi * f * seg[:e - s])
    pad = .03 * (np.sin(2 * np.pi * 130.81 * t) + np.sin(2 * np.pi * 196 * t)) * (0.6 + .4 * np.sin(2 * np.pi * .25 * t))
    a += pad
    def add(at, sig):
        s = int(at * SR); e = min(n, s + len(sig)); a[s:e] += sig[:e - s]
    for at, kind in events:
        if kind == 'tick':
            L = int(.06 * SR); x = np.arange(L) / SR
            add(at, .5 * np.sin(2 * np.pi * 1800 * x) * np.exp(-x * 80))
        elif kind == 'pop':
            L = int(.09 * SR); x = np.arange(L) / SR
            add(at, .25 * np.sin(2 * np.pi * (500 + 2500 * x) * x) * np.exp(-x * 45))
        elif kind == 'ding':
            L = int(1.4 * SR); x = np.arange(L) / SR
            add(at, .35 * (np.sin(2 * np.pi * 1318.5 * x) + .5 * np.sin(2 * np.pi * 1975.5 * x)) * np.exp(-x * 3))
        elif kind == 'whoosh':
            L = int(.45 * SR); x = np.arange(L) / SR
            nz = np.random.RandomState(1).randn(L)
            k = np.ones(40) / 40; nz = np.convolve(nz, k, 'same')
            add(at, .5 * nz * np.sin(np.pi * x / x[-1]))
    a = a / max(1e-6, np.abs(a).max()) * .85
    pcm = (a * 32767).astype(np.int16); st = np.stack([pcm, pcm], 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())

if __name__ == '__main__':
    a = sys.argv[1:]
    render(a[0], a[1], a[2], a[3], a[4], a[5] if len(a) > 5 else None)
