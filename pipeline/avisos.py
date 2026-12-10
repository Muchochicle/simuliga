"""Avisos al momento: cuando un partido recién acabado mueve mucho una probabilidad, lo publica.

Se ejecuta después de build.py. Lee data.json (sección «changes»: resultados nuevos y lo que han
movido) y publica un texto corto en Telegram y/o Bluesky si algún cambio supera el umbral.
Guarda en site/avisos.json los partidos ya avisados para no repetir (también sin secretos,
para no soltar avisos viejos el día que se configuren).

Uso: python pipeline/avisos.py [--umbral 0.05] [--dry-run]
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from social import telegram_text, bluesky  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
FEM = {'RSO'}
QUE = {'title': 'ganar la Liga', 'top4': 'Champions', 'releg': 'descenso'}


def pct(p):
    if p <= 0:
        return '0 %'
    if p < 0.001:
        return '<0,1 %'
    if 0.999 < p < 1:
        return '>99,9 %'
    if p >= 1:
        return '100 %'
    return f'{p * 100:.1f} %'.replace('.', ',')


def key(r):
    return f"{r['date']}:{r['h']}-{r['a']}"


def compose(data, umbral, avisados):
    """Devuelve (texto o None, resultados que quedan avisados). Solo avisa de partidos de ayer u hoy:
    los más antiguos (primera puesta en marcha, días sin datos) se marcan sin publicar."""
    ch = data.get('changes') or {}
    nuevos = [r for r in ch.get('results', []) if key(r) not in avisados]
    if not nuevos:
        return None, []
    desde = (dt.date.fromisoformat(data['generated'][:10]) - dt.timedelta(days=1)).isoformat()
    recientes = [r for r in nuevos if r['date'] >= desde]
    N = data['names']
    grandes = [d for d in ch.get('deltas', []) if abs(d['d']) >= umbral]
    if len(recientes) < len(nuevos) or not grandes:  # con partidos viejos mezclados, los cambios no serían de hoy
        return None, nuevos
    # el resultado que explica los cambios primero; si acaban muchos a la vez, solo los que importan
    mov = {d['team'] for d in grandes}
    rel = [r for r in recientes if r['h'] in mov or r['a'] in mov] or recientes
    shown = rel[:3]
    res = ' · '.join(f"{N[r['h']]} {r['hg']}-{r['ag']} {N[r['a']]}" for r in shown)
    extra = len(recientes) - len(shown)
    head = ('Final: ' if len(recientes) == 1 else 'Finales: ') + res + (f' (y {extra} más)' if extra else '')
    lines = [f"{'↑' if d['d'] > 0 else '↓'} {N[d['team']]}, {QUE[d['metric']]}: {pct(d['before'])} → {pct(d['after'])}"
             for d in grandes[:4]]
    return head + '\n\n' + '\n'.join(lines), nuevos


PAGINA = {'title': 'quien-gana-la-liga/', 'top4': 'quien-va-a-la-champions/', 'releg': 'quien-baja-a-segunda/'}


def tema(data, umbral):
    """Página que mejor explica el aviso: la del cambio más grande."""
    grandes = [d for d in (data.get('changes') or {}).get('deltas', []) if abs(d['d']) >= umbral]
    return PAGINA[max(grandes, key=lambda d: abs(d['d']))['metric']] if grandes else ''


def fit(text, url, limit=300):
    """Bluesky admite 300 caracteres: si no cabe, quita líneas de cambios por el final."""
    tail = f'\n\n{url}' if url else ''
    lines = text.split('\n')
    while len('\n'.join(lines) + tail) > limit and len(lines) > 3:
        lines.pop()
    out = '\n'.join(lines)
    if len(out + tail) > limit:
        out = out[:limit - len(tail) - 1].rstrip() + '…'
    return out + tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--umbral', type=float, default=0.05)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    data = json.load(open(os.path.join(SITE, 'data.json')))
    path = os.path.join(SITE, 'avisos.json')
    log = json.load(open(path)) if os.path.exists(path) else {'avisados': [], 'publicados': []}
    text, nuevos = compose(data, a.umbral, set(log['avisados']))
    if not nuevos:
        print('No hay resultados nuevos que avisar.'); return
    url = (os.environ.get('SITE_URL') or '').rstrip('/')
    url = url + '/' + tema(data, a.umbral) if url else ''
    if text:
        text = fit(text, url)
    targets = [n for n, ok in (('telegram', os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT')),
                               ('bluesky', os.environ.get('BSKY_HANDLE') and os.environ.get('BSKY_APP_PASSWORD'))) if ok]
    print(text or f'Sin aviso: ningún cambio llega al {a.umbral * 100:.0f} % o hay resultados de días anteriores.')
    if a.dry_run:
        print('Simulación: publicaría en', (targets or 'ninguna red (faltan secretos)') if text else 'ninguna red'); return
    if text and targets:
        if 'telegram' in targets:
            telegram_text(os.environ['TELEGRAM_TOKEN'], os.environ['TELEGRAM_CHAT'], text); print('Publicado en Telegram')
        if 'bluesky' in targets:
            bluesky(os.environ['BSKY_HANDLE'], os.environ['BSKY_APP_PASSWORD'], text, url=url); print('Publicado en Bluesky')
        log['publicados'] = (log['publicados'] + [{'when': data.get('generated'), 'text': text}])[-50:]
    log['avisados'] = (log['avisados'] + [key(r) for r in nuevos])[-400:]
    json.dump(log, open(path, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
