"""Crónica tras cada partido: el resultado y lo que cambia para los dos equipos, en frases normales.

Se ejecuta después de build.py, cuando ha acabado algún partido. Publica un texto por partido en
Bluesky y en X (en las redes cuyos secretos existan) y guarda en site/cronicas.json los partidos
ya contados, para no repetir. Telegram no: allí solo van los avisos de cambios grandes (avisos.py),
que usan estas mismas frases.

Ejemplo: «El Betis no pasa del empate ante el Racing (1-1) y se le complica entrar en la Champions: ahora
se clasifica en el 50 % de las temporadas simuladas, cuando antes del partido lo hacía en el 58 %.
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
# Con la Champions siempre se habla de clasificarse (plaza, puestos, entrar), nunca de jugarla:
# «pelea por la Champions» puede sonar a que la está disputando y le pueden eliminar.
PRES = {'title': 'es campeón', 'top4': 'se clasifica', 'releg': 'baja'}
IMP = {'title': 'lo era', 'top4': 'lo hacía', 'releg': 'bajaba'}
FR = {  # frases por métrica
    'title': dict(tener='el título', enc='encarrilado', hacia='el título', escapa='el título', afianza='se acerca un poco más al título',
                  acerca='se acerca al título', aleja='se aleja un poco más del título', complica='se le complica el título',
                  pelea='la pelea por el título', lejos='el título', opciones='sus opciones de título',
                  segura='ya es campeón en prácticamente todas las temporadas simuladas',
                  adios='se despide del título: ya casi no es campeón en ninguna temporada simulada', adios2='se despide del título'),
    'top4': dict(tener='la plaza de Champions', enc='encarrilada', hacia='una plaza de Champions', escapa='la plaza de Champions',
                 afianza='afianza su plaza de Champions', acerca='se acerca a los puestos de Champions',
                 aleja='se aleja un poco más de los puestos de Champions', complica='se le complica entrar en la Champions',
                 pelea='la pelea por entrar en la Champions', lejos='la plaza de Champions', opciones='sus opciones de entrar en la Champions',
                 segura='tiene la plaza de Champions prácticamente asegurada',
                 adios='se despide de entrar en la Champions: ya casi no se clasifica en ninguna temporada simulada',
                 adios2='se despide de entrar en la Champions'),
    'releg': dict(tener='la permanencia', enc='encarrilada', opciones='su riesgo de descenso',
                  segura='su descenso es casi seguro: baja en prácticamente todas las temporadas simuladas',
                  adios='deja atrás el descenso: ya casi no baja en ninguna temporada simulada'),
}


def objetivo(m, x):
    """Probabilidad de lo que el equipo quiere: título, plaza de Champions o salvarse (1 − descenso)."""
    return 1 - x if m == 'releg' else x


def tono(m, b, a):
    """(conector, frase) según cuánto cambia y desde qué nivel: con un 96 % de plaza de Champions, perder
    un punto no es «se le complica», es «sigue con la plaza de Champions muy bien encarrilada»."""
    g, d, P, f = bueno(m, b, a), abs(a - b), objetivo(m, a), FR[m]
    alto, bajo = P >= 0.85, P <= 0.15
    bien = f"sigue con {f['tener']} muy bien {f['enc']}"
    if m == 'releg':
        if d >= 0.10:
            return ' y ', 'toma aire en la pelea por no bajar' if g > 0 else 'se mete en un buen lío'
        if g > 0:
            return ' y ', 'se aleja del descenso' if d >= 0.03 else ('sigue lejos del descenso' if alto else 'respira un poco')
        if alto:
            return ', aunque ', 'sigue lejos del descenso'
        if bajo:
            return ' y ', 'se hunde un poco más'
        return ' y ', 'se le complica la permanencia'
    if d >= 0.10:
        return ' y ', (f"da un gran paso hacia {f['hacia']}" if g > 0 else f"ve cómo se le escapa {f['escapa']}")
    if d >= 0.03:
        if g > 0:
            return ' y ', f['afianza'] if alto else f['acerca']
        if alto:
            return ', aunque ', f"sigue con {f['tener']} bien {f['enc']}"
        return ' y ', f['aleja'] if bajo else f['complica']
    # cambio pequeño (1-3 puntos)
    if alto:
        return (' y ' if g > 0 else ', aunque '), bien
    if bajo:
        return ' y ', (f"gana algo de terreno, aunque {f['lejos']} sigue lejos" if g > 0 else f['aleja'])
    return ' y ', f"{'gana' if g > 0 else 'pierde'} algo de terreno en {f['pelea']}"


def efecto(m, b, a, key):
    """(conector, lo que le pasa al protagonista) para encadenar tras el resultado."""
    if a >= 0.995:
        return ' y ', FR[m]['segura']
    if a <= 0.005:
        return ' y ', FR[m]['adios']
    con, expr = tono(m, b, a)
    return con, expr + pick(key + m, [
        f': ahora {PRES[m]} {en(a, b)} de las temporadas simuladas, cuando antes del partido {IMP[m]} {en(b, a)}',
        f': {PRES[m]} {en(a, b)} de las temporadas simuladas (antes del partido, {en(b, a)})',
    ])


def efecto_corto(m, b, a):
    """Variante corta del efecto, por si el texto no cabe."""
    if a >= 0.995 or a <= 0.005:
        return efecto(m, b, a, '')
    con, expr = tono(m, b, a)
    verbo = ('sube' if a > b else 'baja') if m == 'releg' else ('suben' if a > b else 'bajan')
    return con, f"{expr}: {FR[m]['opciones']} {verbo} {de_a(b, a)}"


def segunda(data, t, m, b, a):
    """Una frase para el otro equipo, con el mismo cuidado por el nivel."""
    T = cap(el(data, t))
    g, d, P = bueno(m, b, a), abs(a - b), objetivo(m, a)
    if m == 'releg':
        if a >= 0.995:
            return f'Para {el(data, t)} es casi una condena: baja en prácticamente todas las temporadas simuladas.'
        if a <= 0.005:
            return f'{T} deja atrás el descenso: ya casi no baja en ninguna temporada simulada.'
        if g > 0:
            return f"{T} respira{' un poco' if d < 0.05 else ''}: su riesgo de descenso baja {de_a(b, a)}."
        if d < 0.03 and P >= 0.85:
            return f'{T} apenas lo nota: su riesgo de descenso pasa {de_a(b, a)}.'
        return f'Malas noticias para {el(data, t)}: su riesgo de descenso sube {de_a(b, a)}.'
    f = FR[m]
    if a >= 0.995:
        return f"{T} {f['segura']}."
    if a <= 0.005:
        return f"{T} {f['adios2']}."
    if P >= 0.85 and d < 0.03:
        return f"{T} sigue con {f['tener']} muy bien {f['enc']}: {de_a(b, a)}."
    if P <= 0.15 and g < 0:
        return f"{T} {f['aleja']}: {de_a(b, a)}."
    return f"{T} {'gana' if g > 0 else 'pierde'} terreno en {f['pelea']}: {de_a(b, a)}."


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
    con, ef = efecto(m, b, a, key)
    con2, ef2 = efecto_corto(m, b, a)
    s1 = resultado(data, r, t, bueno(m, b, a)) + con + ef + '.'
    s1c = resultado(data, r, t, bueno(m, b, a)) + con2 + ef2 + '.'
    s2 = segunda(data, other[0], *other[1]) if other[1] else sentencia(data, other[0], vals.get(other[0], {}))
    for txt in (f'{s1} {s2}'.strip(), f'{s1c} {s2}'.strip(), s1, s1c):
        if len(txt) <= limite:
            return txt
    return s1c[:limite - 1].rstrip() + '…'


TEMA = {'title': 'quien-gana-la-liga/', 'top4': 'quien-va-a-la-champions/', 'releg': 'quien-baja-a-segunda/'}


def enlace(data, r, vals=None):
    """Página a la que enlaza la crónica: la de la pregunta que protagoniza el partido. Su imagen de vista
    previa enseña las cifras de ahora; la de /partido/ enseñaba los pronósticos de antes de jugarse y no cuadraba."""
    vals = vals if vals is not None else valores(data)
    fh, fa = foco(vals.get(r['h'], {})), foco(vals.get(r['a'], {}))
    f = max([x for x in (fh, fa) if x], key=lambda x: abs(x[2] - x[1]), default=None)
    return TEMA[f[0]] if f else ''


IMAGEN = {'quien-gana-la-liga/': 'titulo.png', 'quien-va-a-la-champions/': 'champions.png', 'quien-baja-a-segunda/': 'descenso.png'}


def imagen_x(data, r, vals=None):
    """Imagen que acompaña la crónica en X: la de la pregunta que protagoniza el partido, ya con las cifras
    de después del partido (build.py la acaba de generar). En X no va el enlace, así que la imagen hace de vista previa."""
    f = IMAGEN.get(enlace(data, r, vals))
    path = os.path.join(SITE, 'share', f) if f else ''
    return open(path, 'rb').read() if path and os.path.exists(path) else None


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
    base = (os.environ.get('SITE_URL') or '').rstrip('/')
    vals = valores(data)
    for r in frescos:
        txt = frase(data, r, vals=vals)
        url = f'{base}/{enlace(data, r, vals)}' if base else ''
        bsky = txt + (f'\n\n{url}' if url and len(txt) + len(url) + 2 <= 300 else '')
        print(f'— {key(r)}\n{txt}')
        if a.dry_run:
            continue
        try:
            if red('bluesky'):
                bluesky(os.environ['BSKY_HANDLE'], os.environ['BSKY_APP_PASSWORD'], bsky, url=url if url in bsky else ''); print('  Bluesky: publicado')
            if red('x'):
                x_post(txt, imagen_x(data, r, vals)); print('  X: publicado')  # sin enlace (X le quita alcance y cuesta más), con imagen
        except Exception as e:  # una red caída no debe parar la web
            print(f'  Error al publicar: {e}')
        log['publicados'] = (log['publicados'] + [{'partido': key(r), 'texto': txt}])[-100:]
    if a.dry_run:
        print('Simulación: no se publica ni se guarda nada.'); return
    log['contados'] = (log['contados'] + [key(r) for r in nuevos])[-600:]
    json.dump(log, open(path, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
