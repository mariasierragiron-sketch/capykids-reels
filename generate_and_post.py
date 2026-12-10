"""Genera el siguiente reto de letras de la cola activa, lo publica en
@capy_kids y avanza el índice. Pensado para ejecutarse una vez al día desde
una tarea programada, sin supervisión.

Uso: python3 generate_and_post.py [--dry-run]
"""
import json, os, random, subprocess, sys, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from reto_letras import render

MESES = ['ENE', 'FEB', 'MAR', 'ABR', 'MAY', 'JUN', 'JUL', 'AGO', 'SEP', 'OCT', 'NOV', 'DIC']


def load(path, default):
    p = os.path.join(HERE, path)
    if not os.path.exists(p):
        return default
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def save(path, data):
    with open(os.path.join(HERE, path), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def scramble(word):
    letters = list(word)
    rnd = random.Random()
    for _ in range(20):
        rnd.shuffle(letters)
        if ''.join(letters) != word:
            return ''.join(letters)
    return ''.join(letters)


def next_active_entry(bank, state):
    active = [e for e in bank if e.get('active')]
    if not active:
        return None, state
    idx = state.get('index', 0) % len(active)
    state['index'] = (idx + 1) % len(active)
    return active[idx], state


def main():
    dry_run = '--dry-run' in sys.argv
    bank = load('word_bank.json', [])
    state = load('state.json', {'index': 0})
    entry, state = next_active_entry(bank, state)
    if entry is None:
        print('No hay palabras activas en word_bank.json (todas en active:false).')
        return 1

    today = datetime.date.today()
    day_label = f'{today.day} {MESES[today.month - 1]}'
    word = entry['word']
    scr = scramble(word)
    img = os.path.join(HERE, entry['img']) if entry.get('img') else None

    out_dir = os.path.join(HERE, 'renders')
    os.makedirs(out_dir, exist_ok=True)
    fname = f"{today.isoformat()}_{word.lower()}.mp4"
    out_path = os.path.join(out_dir, fname)

    render(word, scr, day_label, entry['hint'], out_path, img,
           badge=entry['badge'], book_lines=tuple(entry['book_lines']),
           subtitle=entry['subtitle'], keyword=entry['keyword'])

    print(f"Vídeo generado: {out_path}")

    if dry_run:
        print('Modo --dry-run: no se publica ni se avanza la cola.')
        return 0

    # Sube el mp4 al repo para tener una URL pública (raw.githubusercontent.com)
    # y publícalo en Instagram usando las herramientas MCP de Instagram
    # (crear contenedor REELS con esa video_url + publicar), con el caption
    # de entry. Después, guarda el nuevo estado.
    save('state.json', state)
    print(json.dumps({
        'word': word, 'scrambled': scr, 'keyword': entry['keyword'],
        'video_path': out_path, 'dm_message': entry['dm_message'],
        'product_url': entry['product_url'],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
