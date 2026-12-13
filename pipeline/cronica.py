"""Crónica tras cada partido: el resultado y lo que cambia para los dos equipos, en frases normales.

Se ejecuta después de build.py, cuando ha acabado algún partido. Publica un texto por partido en
Bluesky y en X (en las redes cuyos secretos existan) y guarda en site/cronicas.json los partidos
ya contados, para no repetir. Telegram no: allí solo van los avisos de cambios grandes (avisos.py),
que usan estas mismas frases.

Ejemplo: «El Betis no pasa del empate ante el Racing (1-1) y se le complica la Champions: ahora la
alcanza en el 50 % de las temporadas simuladas, cuando antes del partido lo hacía en el 58 %.
El Racing respira un poco: su riesgo de descenso baja del 18 % al 14 %.»

Uso: python pipeline/cronica.py [--dry-run]
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
FEM = {'RSO'}  # «la Real Sociedad»; el resto, «el»
SHORT = {'BAR': 'Barça', 'RMA': 'Madrid', 'ATM': 'Atlético'}
METRICS = ('title', 'top4', 'releg')
LIMITE = 280  # X; Bluesky admite 300


# ---------- nombres con su artículo ----------
def _nm(data, t):
    return SHORT.get(t) or data['names'][t]


def el(data, t):
    return ('la ' if t in FEM else 'el ') + _nm(data, t)


def al(data, t):
    return ('a la ' if t in FEM else 'al ') + _nm(data, t)


def del_(data, t):
    return ('de la ' if t in FEM else 'del ') + _nm(data, t)


def cap(s):
    return s[:1].upper() + s[1:]


# ---------- cifras ----------
def num(p, otra=None):
    """«16 %»; con una décima si al redondear quedaría igual que la otra cifra."""
    if p < 0.01:
        return 'menos del 1 %'
    if p > 0.99 and p < 1:
        return 'más del 99 %'
    if otra is not None and round(100 * p) == round(100 * otra) and abs(p - otra) >= 0.001:
        return f'{100 * p:.1f} %'.replace('.', ',')
    return f'{round(100 * p)} %'


def en(p, otra=None):
    n = num(p, otra)
    return 'en ' + n if n.startswith(('menos', 'más')) else 'en el ' + n


def de_a(b, a):
    nb, na = num(b, a), num(a, b)
    return ('de ' + nb if nb.startswith(('menos', 'más')) else 'del ' + nb) + (' a ' + na if na.startswith(('menos', 'más')) else ' al ' + na)


def pick(key, options):
    """Elige una variante fija para cada partido (el mismo texto si se vuelve a generar)."""
    return options[int(hashlib.md5(key.encode()).hexdigest(), 16) % len(options)]


# ---------- qué se juega cada equipo ----------
def valores(data):
    """{equipo: {métrica: (antes, después)}} para la última actualización."""
    ch = data.get('changes') or {}
    after = {t['id']: {m: t[m] for m in METRICS} for t in data.get('teams', [])}
    before = {t: dict(v) for t, v in (ch.get('before') or {}).items()}
    for d in ch.get('deltas', []):  # sin «before» completo (datos antiguos), lo que haya en los cambios
        before.setdefault(d['team'], {}).setdefault(d['metric'], d['before'])
        after.setdefault(d['team'], {}).setdefault(d['metric'], d['after'])
    out = {}
    for t in set(after) | set(before):
        for m in METRICS:
            a = after.get(t, {}).get(m)
            b = before.get(t, {}).get(m, a)
            if a is not None and b is not None:
                out.setdefault(t, {})[m] = (b, a)
    return out


def foco(v):
    """(métrica, antes, después) que más le importa a un equipo, o None si no se juega nada."""
    c = [(m, b, a) for m, (b, a) in v.items() if not (min(b, a) >= 0.995 or max(b, a) <= 0.005)]
    if not c:
        return None
    m, b, a = max(c, key=lambda x: (abs(x[2] - x[1]), -abs(x[2] - 0.5)))
    return (m, b, a) if abs(a - b) >= 0.01 and max(a, b) >= 0.02 else None


def bueno(m, b, a):
    return (a - b) * (-1 if m == 'releg' else 1)


# ---------- frases ----------
OBJ = {'title': 'el título', 'top4': 'la Champions', 'releg': 'el descenso'}
PRES = {'title': 'es campeón', 'top4': 'la alcanza', 'releg': 'baja'}
IMP = {'title': 'lo era', 'top4': 'lo hacía', 'releg': 'bajaba'}


def efecto(m, b, a, key):
    """Lo que le pasa al equipo protagonista, para encadenar tras «y …»."""
    g, big = bueno(m, b, a), abs(a - b) >= 0.10
    if a >= 0.995:
        return {'title': 'ya es campeón en prácticamente todas las temporadas simuladas',
                'top4': 'tiene la Champions prácticamente asegurada',
                'releg': 'su descenso es casi seguro: baja en prácticamente todas las temporadas simuladas'}[m]
    if a <= 0.005:
        return {'title': 'se despide del título: ya casi no es campeón en ninguna temporada simulada',
                'top4': 'se despide de la Champions: ya casi no la alcanza en ninguna temporada simulada',
                'releg': 'deja atrás el descenso: ya casi no baja en ninguna temporada simulada'}[m]
    if g > 0:
        expr = {'title': ('da un gran paso hacia el título' if big else 'se acerca al título'),
                'top4': ('da un gran paso hacia la Champions' if big else 'se acerca a la Champions'),
                'releg': ('toma aire en la pelea por no bajar' if big else 'se aleja del descenso')}[m]
    else:
        expr = {'title': ('ve cómo se le escapa el título' if big else 'se aleja del título'),
                'top4': ('ve cómo se le escapa la Champions' if big else 'se le complica la Champions'),
                'releg': ('se mete en un buen lío' if big else 'se le complica la permanencia')}[m]
    return expr + pick(key + m, [
        f': ahora {PRES[m]} {en(a, b)} de las temporadas simuladas, cuando antes del partido {IMP[m]} {en(b, a)}',
        f': {PRES[m]} {en(a, b)} de las temporadas simuladas (antes del partido, {en(b, a)})',
    ])


def efecto_corto(m, b, a):
    """Variante corta del efecto, por si el texto no cabe."""
    g = bueno(m, b, a)
    if a >= 0.995 or a <= 0.005:
        return efecto(m, b, a, '')
    que = {'title': 'sus opciones de título', 'top4': 'sus opciones de Champions', 'releg': 'su riesgo de descenso'}[m]
    verbo = 'suben' if a > b else 'bajan'
    if m == 'releg':
        verbo = 'sube' if a > b else 'baja'
    return ('se acerca a su objetivo' if g > 0 else 'da un paso atrás') + f': {que} {verbo} {de_a(b, a)}'


def segunda(data, t, m, b, a):
    """Una frase para el otro equipo."""
    T = cap(el(data, t))
    g = bueno(m, b, a)
    poco = ' un poco' if abs(a - b) < 0.05 else ''
    if m == 'releg':
        if a >= 0.995:
            return f'Para {el(data, t)} es casi una condena: baja en prácticamente todas las temporadas simuladas.'
        if a <= 0.005:
            return f'{T} deja atrás el descenso: ya casi no baja en ninguna temporada simulada.'
        return (f'{T} respira{poco}: su riesgo de descenso baja {de_a(b, a)}.' if g > 0 else
                f'Malas noticias para {el(data, t)}: su riesgo de descenso sube {de_a(b, a)}.')
    que = 'el título' if m == 'title' else 'la Champions'
    if a >= 0.995:
        return f'{T} es campeón en prácticamente todas las temporadas simuladas.' if m == 'title' else f'{T} tiene la Champions prácticamente asegurada.'
    if a <= 0.005:
        return f'{T} se despide de {que}.'
    return f"{T} {'gana' if g > 0 else 'pierde'} terreno en la pelea por {que}: {de_a(b, a)}."


def sentencia(data, t, v):
    """Para un equipo cuya suerte ya está casi decidida: una frase que lo recuerda (o nada)."""
    todas = lambda p: 'prácticamente todas las temporadas simuladas' if p >= 0.995 else f'{en(p)[3:]} de las temporadas simuladas'
    rl, ti = v.get('releg', (0, 0))[1], v.get('title', (0, 0))[1]
    if rl >= 0.98:
        return f'Para {el(data, t)} es casi una condena: baja en {todas(rl)}.'
    if ti >= 0.98:
        return f'{cap(el(data, t))} es campeón en {todas(ti)}.'
    return ''


def resultado(data, r, t, g):
    """Resultado contado desde el equipo t (sujeto de la frase). g: ¿le ha ido bien en la simulación?"""
    h, a, hg, ag = r['h'], r['a'], r['hg'], r['ag']
    s, key = f'({hg}-{ag})', f"{r.get('date')}:{h}-{a}"
    T, casa = cap(el(data, t)), t == h
    o = a if casa else h
    mine, theirs = (hg, ag) if casa else (ag, hg)
    if mine > theirs:
        if mine - theirs >= 3:
            return f'{T} golea {al(data, o)} {s}' if casa else f'{T} golea en el campo {del_(data, o)} {s}'
        return pick(key, [f'{T} gana {al(data, o)} {s}', f'{T} se impone {al(data, o)} {s}', f'{T} vence {al(data, o)} {s}']) if casa else \
            pick(key, [f'{T} gana en el campo {del_(data, o)} {s}', f'{T} se impone a domicilio {al(data, o)} {s}', f'{T} asalta el campo {del_(data, o)} {s}'])
    if mine < theirs:
        return pick(key, [f'{T} pierde en casa ante {el(data, o)} {s}', f'{T} cae ante {el(data, o)} {s}']) if casa else \
            pick(key, [f'{T} pierde en el campo {del_(data, o)} {s}', f'{T} cae ante {el(data, o)} {s}'])
    if g < 0:
        return f'{T} no pasa del empate ante {el(data, o)} {s}'
    if not casa and g > 0:
        return f'{T} saca un empate del campo {del_(data, o)} {s}'
    return f'{T} empata con {el(data, o)} {s}'


def frase(data, r, limite=LIMITE, vals=None):
    """Texto para un partido acabado (r: h, a, hg, ag, date). Cabe en `limite` caracteres."""
    vals = vals if vals is not None else valores(data)
    key = f"{r.get('date')}:{r['h']}-{r['a']}"
    fh, fa = foco(vals.get(r['h'], {})), foco(vals.get(r['a'], {}))
    if not fh and not fa:
        T = cap(el(data, r['h']))
        if r['hg'] == r['ag']:
            txt = f"{T} y {el(data, r['a'])} empatan ({r['hg']}-{r['ag']}), un resultado que apenas mueve sus opciones."
        else:
            txt = resultado(data, r, r['h'] if r['hg'] > r['ag'] else r['a'], 0) + ', un resultado que apenas mueve sus opciones.'
        for t in (r['h'], r['a']):
            extra = sentencia(data, t, vals.get(t, {}))
            if extra and len(txt) + 1 + len(extra) <= limite:
                txt += ' ' + extra
        return txt
    # protagonista: el equipo al que más le cambia
    (t, f), other = ((r['h'], fh), (r['a'], fa)) if (fh and (not fa or abs(fh[2] - fh[1]) >= abs(fa[2] - fa[1]))) else ((r['a'], fa), (r['h'], fh))
    m, b, a = f
    s1 = resultado(data, r, t, bueno(m, b, a)) + ' y ' + efecto(m, b, a, key) + '.'
    s1c = resultado(data, r, t, bueno(m, b, a)) + ' y ' + efecto_corto(m, b, a) + '.'
    s2 = segunda(data, other[0], *other[1]) if other[1] else sentencia(data, other[0], vals.get(other[0], {}))
    for txt in (f'{s1} {s2}'.strip(), f'{s1c} {s2}'.strip(), s1, s1c):
        if len(txt) <= limite:
            return txt
    return s1c[:limite - 1].rstrip() + '…'


def key(r):
    return f"{r['date']}:{r['h']}-{r['a']}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    from social import bluesky, x_post, red
    data = json.load(open(os.path.join(SITE, 'data.json')))
    path = os.path.join(SITE, 'cronicas.json')
    log = json.load(open(path)) if os.path.exists(path) else {'contados': [], 'publicados': []}
    hechos = set(log['contados'])
    ch = data.get('changes') or {}
    nuevos = [r for r in ch.get('results', []) if key(r) not in hechos]
    if not nuevos:
        print('No hay partidos nuevos que contar.'); return
    if not ch.get('nuevos'):
        # cambios arrastrados de una actualización anterior (los datos aún no traían el resultado nuevo,
        # o es el repaso diario): no se publican tarde; se apuntan como contados
        print('Los cambios no son de esta actualización: no se publica.')
        if not a.dry_run:
            log['contados'] = (log['contados'] + [key(r) for r in nuevos])[-600:]
            json.dump(log, open(path, 'w'), ensure_ascii=False, indent=1)
        return
    # solo partidos de ayer u hoy: con resultados viejos mezclados, los cambios no serían de ese partido
    desde = (dt.date.fromisoformat(data['generated'][:10]) - dt.timedelta(days=1)).isoformat()
    frescos = [r for r in nuevos if r['date'] >= desde]
    if len(frescos) < len(nuevos):
        frescos = []
    url = (os.environ.get('SITE_URL') or '').rstrip('/')
    url = url + '/partido/' if url else ''
    vals = valores(data)
    for r in frescos:
        txt = frase(data, r, vals=vals)
        bsky = txt + (f'\n\n{url}' if url and len(txt) + len(url) + 2 <= 300 else '')
        print(f'— {key(r)}\n{txt}')
        if a.dry_run:
            continue
        try:
            if red('bluesky'):
                bluesky(os.environ['BSKY_HANDLE'], os.environ['BSKY_APP_PASSWORD'], bsky, url=url if url in bsky else ''); print('  Bluesky: publicado')
            if red('x'):
                x_post(txt); print('  X: publicado')  # sin enlace: en X un post con enlace cuesta mucho más
        except Exception as e:  # una red caída no debe parar la web
            print(f'  Error al publicar: {e}')
        log['publicados'] = (log['publicados'] + [{'partido': key(r), 'texto': txt}])[-100:]
    if a.dry_run:
        print('Simulación: no se publica ni se guarda nada.'); return
    log['contados'] = (log['contados'] + [key(r) for r in nuevos])[-600:]
    json.dump(log, open(path, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
