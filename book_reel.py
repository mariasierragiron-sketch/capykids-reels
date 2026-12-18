"""Reel largo: gancho + portada + páginas del interior + cierre.
Mismo formato que María monta a mano en Blender con "largo_*.mp4": no solo
enseña la portada, enseña contenido real de dentro del libro con una
pregunta interactiva por página (gancho para comentarios).

Reutiliza los helpers visuales de cover_reveal.py.

Uso (ver también build_example() al final del archivo):
    from book_reel import render
    render(
        cover_path="assets/elfo_cover.png",
        hook=("¿Qué pasa con el elfo", "después de Navidad?"),
        pages=[("assets/elfo_pag1.png", "¿Ves las 7 inocentadas?"),
               ("assets/elfo_pag2.png", "¿Qué figura aparece en el cielo?")],
        title=("El Elfo que Esperó", "a los Reyes Magos"),
        subtitle="11 misiones hasta Reyes",
        info="6 a 10 años · En Amazon",
        out="renders/elfo_largo.mp4",
    )
"""
import os, subprocess
from PIL import Image, ImageDraw
from cover_reveal import (W, H, FPS, F, FB, FM, GOLD, CREAM, ctext, wrap,
                           dominant_dark_bg, background, tilted_cover,
                           ease_io, ease_out_back)

T_HOOK = 1.4
T_COVER = 2.6
T_PAGE = 3.2   # por página
T_CLOSE = 3.2


def page_card(img_path, max_w=860, max_h=1150):
    im = Image.open(img_path).convert('RGB')
    r = min(max_w / im.width, max_h / im.height)
    im = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
    pad = 18
    card = Image.new('RGBA', (im.width + 2 * pad, im.height + 2 * pad + 10), (255, 255, 255, 255))
    card.paste(im, (pad, pad))
    # sombra simple
    sh = Image.new('RGBA', card.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((6, 14, card.width - 2, card.height - 2), 14, fill=(0, 0, 0, 90))
    out = Image.new('RGBA', card.size, (0, 0, 0, 0))
    out.alpha_composite(sh)
    out.alpha_composite(card.convert('RGBA'))
    return out


def render(cover_path, hook, pages, title, subtitle, info, out,
           bio_line="Enlace en la bio", section_label="Así es por dentro"):
    cover = Image.open(cover_path).convert('RGB')
    bg_color = dominant_dark_bg(cover)
    BG = background(bg_color)
    fh, finfo, ftitle, fsub, flabel = F(FB, 86), F(FM, 44), F(FB, 66), F(FM, 40), F(FB, 72)

    dur = T_HOOK + T_COVER + T_PAGE * len(pages) + T_CLOSE
    N = int(dur * FPS)
    cards = [page_card(p) for p, _ in pages]

    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                          '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out],
                         stdin=subprocess.PIPE)

    for k in range(N):
        t = k / FPS
        fr = BG.copy().convert('RGBA'); d = ImageDraw.Draw(fr)

        if t < T_HOOK + T_COVER:
            # --- gancho + portada (igual que cover_reveal) ---
            s_hook = ease_out_back(t / .45)
            L = Image.new('RGBA', (W, 300), (0, 0, 0, 0)); ld = ImageDraw.Draw(L)
            ctext(ld, 10, hook[0], fh, GOLD); ctext(ld, 110, hook[1], fh, GOLD)
            if s_hook > 0.01:
                L2 = L.resize((max(1, int(W * s_hook)), max(1, int(300 * s_hook))))
                fr.alpha_composite(L2, (int((W - L2.width) / 2), 140))
            rt = t - T_HOOK
            if rt < 0:
                scale, tilt = 0.78, 1.0
            else:
                a = ease_io(rt / T_COVER); scale = 0.78 + 0.30 * a; tilt = 1.0 - a
            cov = tilted_cover(cover, scale, tilt)
            fr.alpha_composite(cov, (int((W - cov.width) / 2), int(950 - cov.height / 2)))

        elif t < T_HOOK + T_COVER + T_PAGE * len(pages):
            # --- páginas del interior ---
            pt = t - T_HOOK - T_COVER
            idx = min(int(pt / T_PAGE), len(pages) - 1)
            lt = pt - idx * T_PAGE  # tiempo local dentro de esta página
            card, (_, question) = cards[idx], pages[idx]

            ctext(d, 110, section_label, flabel, GOLD)
            a = ease_out_back(min(lt / .4, 1))
            cw, ch = card.size
            scale = 0.92 + 0.08 * min(lt / .4, 1)
            cs = card.resize((max(1, int(cw * scale)), max(1, int(ch * scale))))
            alpha_mask = cs.split()[-1].point(lambda v: int(v * min(1, a + .3)))
            cs.putalpha(alpha_mask)
            fr.alpha_composite(cs, (int((W - cs.width) / 2), 260))

            qa = ease_out_back(min(lt / .35, 1))
            L = Image.new('RGBA', (W, 140), (0, 0, 0, 0)); ld = ImageDraw.Draw(L)
            for i, ln in enumerate(wrap(ld, question, F(FB, 56), 920)):
                ctext(ld, 10 + i * 68, ln, F(FB, 56), CREAM)
            if qa > 0.01:
                L2 = L.resize((max(1, int(W * qa)), max(1, int(140 * qa))))
                fr.alpha_composite(L2, (int((W - L2.width) / 2), 1620))

        else:
            # --- cierre ---
            ct = t - (T_HOOK + T_COVER + T_PAGE * len(pages))
            a2 = ease_out_back(min(ct / .4, 1))
            cov = tilted_cover(cover, 1.08, 0.0)
            fr.alpha_composite(cov, (int((W - cov.width) / 2), int(920 - cov.height / 2)))
            yb = int(920 + cov.height / 2 + 30)
            L = Image.new('RGBA', (W, 480), (0, 0, 0, 0)); ld = ImageDraw.Draw(L)
            ctext(ld, 0, title[0], ftitle, CREAM); ctext(ld, 80, title[1], ftitle, CREAM)
            ctext(ld, 170, subtitle, fsub, GOLD, False)
            ld.rounded_rectangle((100, 250, 980, 340), 44, fill=GOLD)
            ctext(ld, 270, info, finfo, (40, 24, 14), False)
            ctext(ld, 360, bio_line, F(FM, 40), CREAM, False)
            if a2 > 0.01:
                Ls = L.resize((max(1, int(W * a2)), max(1, int(480 * a2))))
                fr.alpha_composite(Ls, (int((W - Ls.width) / 2), yb))

        fr = fr.convert('RGB'); p.stdin.write(fr.tobytes())
    p.stdin.close(); assert p.wait() == 0


if __name__ == '__main__':
    import sys, json
    cfg = json.load(open(sys.argv[1], encoding='utf-8'))
    render(cfg['cover_path'], tuple(cfg['hook']),
           [(x['img'], x['question']) for x in cfg['pages']],
           tuple(cfg['title']), cfg['subtitle'], cfg['info'], cfg['out'],
           cfg.get('bio_line', 'Enlace en la bio'))
