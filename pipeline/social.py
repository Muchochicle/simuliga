"""Publica una imagen de site/share/ con su texto en Telegram, Bluesky y/o X.

Solo publica en las redes cuyos secretos existan (si no hay ninguno, no hace nada):
  TELEGRAM_TOKEN + TELEGRAM_CHAT   bot de Telegram y canal (p. ej. @simuliga)
  BSKY_HANDLE + BSKY_APP_PASSWORD  cuenta de Bluesky y una contraseña de aplicación
  X_API_KEY + X_API_SECRET + X_ACCESS_TOKEN + X_ACCESS_SECRET
                                   app de X (console.x.com, pago por uso) con permiso de lectura y escritura.
                                   En X no se ponen enlaces: un post con enlace cuesta unas 13 veces más.
  SITE_URL                         dirección de la web, para añadirla al texto
Uso: python pipeline/social.py titulo            (titulo, champions, descenso, jornada, hoy, miercoles, puntos, equipo, clave o anuncio)
     De «hoy» a «clave» son textos sin imagen. En Bluesky (y X) van en 280 caracteres como mucho (el enlace cuenta 23) y nunca
     enlazan a /partido/; Telegram lleva el texto largo:
     «hoy»      los partidos del día, sus probabilidades y lo que más está en juego; enlaza a la pregunta que más se juega.
     «miercoles» un miércoles «puntos» y el siguiente «equipo» (se pueden lanzar también por separado):
       «puntos»   ¿cuántos puntos hacen falta para salvarse y para entrar en Champions?
       «equipo»   el equipo de la semana (los 20 por orden alfabético): puesto y puntos finales más probables.
     «clave»    el partido que más se juega en los próximos 5 días, con qué pasa si cada equipo gana, empata o pierde.
     «anuncio»  una novedad de la web: la imagen y los textos de pipeline/anuncio/. Solo se lanza a mano.
     python pipeline/social.py titulo --dry-run  (enseña lo que publicaría, sin publicar)
"""
from __future__ import annotations
import argparse, base64, datetime as dt, hashlib, hmac, json, os, sys, time, urllib.parse, urllib.request, uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARE = os.path.join(ROOT, 'site', 'share')


def _req(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def telegram(token, chat, caption, png):
    """sendPhoto con un formulario multipart hecho a mano (sin dependencias)."""
    b = uuid.uuid4().hex
    parts = []
    for k, v in (('chat_id', chat), ('caption', caption)):
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="simuliga.png"\r\nContent-Type: image/png\r\n\r\n'.encode()
                 + png + b'\r\n')
    parts.append(f'--{b}--\r\n'.encode())
    return _req(f'https://api.telegram.org/bot{token}/sendPhoto', b''.join(parts), {'Content-Type': f'multipart/form-data; boundary={b}'})


def telegram_text(token, chat, text):
    return _req(f'https://api.telegram.org/bot{token}/sendMessage',
                json.dumps({'chat_id': chat, 'text': text, 'disable_web_page_preview': True}).encode(), {'Content-Type': 'application/json'})


def bluesky_record(text, blob, alt, url):
    rec = {'$type': 'app.bsky.feed.post', 'text': text, 'createdAt': dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z'),
           'langs': ['es']}
    if blob is not None:
        rec['embed'] = {'$type': 'app.bsky.embed.images',
                        'images': [{'alt': alt, 'image': blob, 'aspectRatio': {'width': 1080, 'height': 1350}}]}
    if url and url in text:  # el enlace solo es clicable si se marca con su posición en bytes
        start = text.encode('utf-8').index(url.encode('utf-8'))
        rec['facets'] = [{'index': {'byteStart': start, 'byteEnd': start + len(url.encode('utf-8'))},
                          'features': [{'$type': 'app.bsky.richtext.facet#link', 'uri': url}]}]
    return rec


def bluesky(handle, password, text, png=None, alt='', url=''):
    host = 'https://bsky.social/xrpc/'
    s = _req(host + 'com.atproto.server.createSession', json.dumps({'identifier': handle, 'password': password}).encode(),
             {'Content-Type': 'application/json'})
    auth = {'Authorization': 'Bearer ' + s['accessJwt']}
    blob = _req(host + 'com.atproto.repo.uploadBlob', png, {**auth, 'Content-Type': 'image/png'})['blob'] if png else None
    return _req(host + 'com.atproto.repo.createRecord', json.dumps({'repo': s['did'], 'collection': 'app.bsky.feed.post',
                                                                     'record': bluesky_record(text, blob, alt, url)}).encode(),
                {**auth, 'Content-Type': 'application/json'})


# ---------- X (OAuth 1.0a de usuario, sin dependencias) ----------
def _q(v):
    return urllib.parse.quote(str(v), safe='-._~')


def oauth1(method, url, ck, cs, tk, ts, params=None, nonce=None, stamp=None):
    """Cabecera Authorization de OAuth 1.0a (HMAC-SHA1). `params`: parámetros de formulario o de la URL;
    un cuerpo JSON no entra en la firma."""
    o = {'oauth_consumer_key': ck, 'oauth_nonce': nonce or uuid.uuid4().hex, 'oauth_signature_method': 'HMAC-SHA1',
         'oauth_timestamp': str(stamp or int(time.time())), 'oauth_token': tk, 'oauth_version': '1.0'}
    allp = sorted((_q(k), _q(v)) for k, v in {**o, **(params or {})}.items())
    base = '&'.join([method.upper(), _q(url), _q('&'.join(f'{k}={v}' for k, v in allp))])
    sig = base64.b64encode(hmac.new(f'{_q(cs)}&{_q(ts)}'.encode(), base.encode(), hashlib.sha1).digest()).decode()
    o['oauth_signature'] = sig
    return 'OAuth ' + ', '.join(f'{_q(k)}="{_q(v)}"' for k, v in sorted(o.items()))


def _x(url, body):
    e = os.environ
    auth = oauth1('POST', url, e['X_API_KEY'], e['X_API_SECRET'], e['X_ACCESS_TOKEN'], e['X_ACCESS_SECRET'])
    return _req(url, json.dumps(body).encode(), {'Authorization': auth, 'Content-Type': 'application/json'})


def x_post(text, png=None):
    """Publica en X. Con imagen, la sube primero; si la subida falla, publica solo el texto."""
    body = {'text': text}
    if png:
        try:
            mid = _x('https://api.x.com/2/media/upload', {'media': base64.b64encode(png).decode(), 'media_category': 'tweet_image'})['data']['id']
            body['media'] = {'media_ids': [mid]}
        except Exception as ex:  # noqa: BLE001
            print(f'  X: no se pudo subir la imagen ({ex}); publico solo el texto')
    return _x('https://api.x.com/2/tweets', body)


def x_fit(text, limit=280):
    """X admite 280 caracteres (los acentos cuentan como uno): recorta por líneas y, si hace falta, con «…»."""
    lines = text.split('\n')
    while len('\n'.join(lines)) > limit and len(lines) > 1:
        lines.pop()
    out = '\n'.join(lines).rstrip()
    return out if len(out) <= limit else out[:limit - 1].rstrip() + '…'


PAGINA = {'titulo': 'quien-gana-la-liga/', 'champions': 'quien-va-a-la-champions/', 'descenso': 'quien-baja-a-segunda/',
          'jornada': 'partido/'}
FEM = {'RSO'}
QUE = {'title': 'ganar la Liga', 'top4': 'entrar en Champions', 'releg': 'bajar'}
DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']


def _p0(v):
    return f'{round(100 * v)} %'


TEMA = {'title': 'quien-gana-la-liga/', 'top4': 'quien-va-a-la-champions/', 'releg': 'quien-baja-a-segunda/'}
ASI = {'title': 'Así está la carrera por el título', 'top4': 'Así está la pelea por las plazas de Champions',
       'releg': 'Así está la lucha por la permanencia'}


def _hoy(data, now=None):
    """Partidos de hoy (hora de Madrid), ordenados por hora, y lo que más se juega en ellos (o None)."""
    from zoneinfo import ZoneInfo
    mad = ZoneInfo('Europe/Madrid')
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(mad)
    today = []
    for f in data['fixtures']:
        if f.get('utc'):
            k = dt.datetime.fromisoformat(f['utc'].replace('Z', '+00:00')).astimezone(mad)
            if k.date() == now.date():
                today.append((k, f))
    today.sort(key=lambda x: x[0])
    pairs = {(f['h'], f['a']) for _, f in today}
    best = max(((l, st) for st in data.get('stakes') or [] if (st['h'], st['a']) in pairs for l in st.get('key', [])),
               key=lambda x: x[0]['swing'], default=None)
    return now, today, best


def _en_juego(data, best, corto=False):
    """Frase de lo que más está en juego hoy. Champions = entrar o clasificarse, nunca jugarla."""
    l, st = best
    N = data['names']
    art = lambda i: ('la ' if i in FEM else 'el ') + N[i]
    de = lambda i: ('de la ' if i in FEM else 'del ') + N[i]
    que, verbo = {'releg': ('el descenso', 'baja'), 'title': ('el título', 'gana la Liga'),
                  'top4': ('la plaza de Champions', 'entra en Champions')}[l['metric']]
    v = l['v']
    if corto:  # desde el equipo: si gana, si empata, si pierde
        t = l['team']
        g, e, p = (v[0], v[1], v[2]) if t == st['h'] else (v[2], v[1], v[0])
        pred = {'releg': 'baja a Segunda', 'title': 'es campeona' if t in FEM else 'es campeón', 'top4': 'entra en Champions'}[l['metric']]
        return (f"En juego: {art(t)} {pred} en el {_p0(g)} de las simulaciones si gana, en el {_p0(e)} si empata "
                f"y en el {_p0(p)} si pierde.")
    cola = (f"en el {_p0(v[0])} de las temporadas simuladas si gana {art(st['h'])}, en el {_p0(v[1])} si empatan "
            f"y en el {_p0(v[2])} si gana {art(st['a'])}.")
    return f"Lo que más está en juego: {que} {de(l['team'])}. {verbo[0].upper() + verbo[1:]} {cola}"


def x_len(text):
    """Caracteres según X: cada enlace cuenta como 23."""
    import re
    return len(re.sub(r'https?://\S+', 'x' * 23, text))


def enlace_hoy(best, url):
    """Página a la que lleva el post del día: la de la pregunta que más se juega hoy, o la portada.
    Nunca /partido/: su imagen de vista previa (la jornada) enseña pronósticos de partidos ya jugados."""
    return (url + TEMA[best[0]['metric']]) if url and best else url


def hoy_text(data, now=None, url=''):
    """Texto completo (Telegram): partidos de hoy con su 1X2 y lo que más se juega. None si hoy no hay partidos."""
    now, today, best = _hoy(data, now)
    if not today:
        return None
    N = data['names']
    lines = [f"Hoy en LaLiga · {DIAS[now.weekday()]} {now.day} de {MESES[now.month - 1]}", '']
    for k, f in today:
        lines.append(f"{k:%H:%M} {N[f['h']]} – {N[f['a']]}: {_p0(f['p'][0])} · {_p0(f['p'][1])} · {_p0(f['p'][2])}")
    lines.append('(gana el local · empate · gana el visitante)')
    if best:
        lines += ['', _en_juego(data, best)]
    if url:
        lines += ['', (f"{ASI[best[0]['metric']]}: " if best else 'Todas las probabilidades: ') + enlace_hoy(best, url)]
    return '\n'.join(lines)


def hoy_corto(data, now=None, url=''):
    """Versión que cabe en Bluesky (300) y en X (280, con el enlace como 23), para copiarla tal cual a X:
    partidos, lo que más se juega si cabe y el enlace al final. Si no cabe todo, acorta la leyenda, después
    quita lo que está en juego y, solo si aún no cabe, partidos."""
    now, today, best = _hoy(data, now)
    if not today:
        return None
    N = data['names']
    cab = f"Hoy en LaLiga · {DIAS[now.weekday()]} {now.day} de {MESES[now.month - 1]}"
    filas = [f"{k:%H:%M} {N[f['h']]} – {N[f['a']]}: {_p0(f['p'][0])} · {_p0(f['p'][1])} · {_p0(f['p'][2])}" for k, f in today]
    link = enlace_hoy(best, url)
    pie = [link] if link else []
    extra = [_en_juego(data, best, corto=True)] if best else []
    while True:  # la leyenda corta (la de la quiniela) antes que quitar lo que está en juego o partidos
        for juego, ley in ((extra, '(gana el local · empate · gana el visitante)'), (extra, '(1 · X · 2)'),
                           ([], '(gana el local · empate · gana el visitante)'), ([], '(1 · X · 2)')):
            t = '\n\n'.join([cab, '\n'.join(filas + [ley])] + juego + pie)
            if len(t) <= 300 and x_len(t) <= 280:
                return t
        if len(filas) == 1:
            return x_fit(t, 280)
        filas = filas[:-1]


# ---------- Los miércoles sin partido: «¿Cuántos puntos hacen falta?» y «El equipo de la semana», alternos ----------
INICIO = dt.date(2026, 12, 16)  # primer miércoles: puntos; el siguiente, equipo; y así


def _pc(v):
    """Porcentaje para el texto, sin 0 % ni 100 % engañosos."""
    return 'más del 99 %' if v > 0.995 else 'menos del 1 %' if v < 0.005 else _p0(v)


def _en(v):
    """«en el 55 %», «en más del 99 %» o «en menos del 1 %»."""
    return f'en {_pc(v)}' if v > 0.995 or v < 0.005 else f'en el {_p0(v)}'


def _slug(name):
    import unicodedata
    s = ''.join(c for c in unicodedata.normalize('NFD', name.lower()) if unicodedata.category(c) != 'Mn')
    return '-'.join(''.join(c if c.isalnum() else ' ' for c in s).split())


def _semana(now):
    from zoneinfo import ZoneInfo
    hoy = (now or dt.datetime.now(dt.timezone.utc)).astimezone(ZoneInfo('Europe/Madrid')).date()
    return (hoy - INICIO).days // 7


def miercoles(now=None):
    """Qué toca este miércoles: 'puntos' una semana y 'equipo' la siguiente."""
    return 'puntos' if _semana(now) % 2 == 0 else 'equipo'


def _corte(tabla, q):
    """Primer total de puntos con el que se consigue en al menos `q` de las simulaciones: (puntos, probabilidad)."""
    return next(((p, r) for p, r in tabla if r >= q), None)


def _faltan(data):
    """Puntos y partidos que le quedan a cada equipo."""
    quedan = {t: 0 for t in data['names']}
    for f in data['fixtures']:
        quedan[f['h']] = quedan.get(f['h'], 0) + 1; quedan[f['a']] = quedan.get(f['a'], 0) + 1
    return quedan


def post_puntos(data, now=None, url=''):
    """(texto largo, texto corto, enlace) de «¿Cuántos puntos hacen falta para salvarse?», o None sin datos."""
    u = data.get('umbrales') or {}
    sal, cha = u.get('salvarse') or [], u.get('champions') or []
    s50, s90 = _corte(sal, 0.5), _corte(sal, 0.9)
    if not (s50 and s90):
        return None
    c50, c90 = _corte(cha, 0.5), _corte(cha, 0.9)
    n = f"{data.get('n_sims', 100000):,}".replace(',', '.')
    if s90[0] == 40:
        t40 = f"con 40, los famosos 40 puntos, en el {_p0(s90[1])}."
    else:
        r40 = dict(sal).get(40)
        t40 = f"con {s90[0]}, en el {_p0(s90[1])}." + (
            f" ¿Y los famosos 40? Salvan en el {_pc(r40)}." if r40 is not None else
            (' Los famosos 40 salvan casi siempre.' if 40 > sal[-1][0] else ''))
    cab = (f"¿Cuántos puntos hacen falta para salvarse? En las {n} temporadas simuladas, con {s50[0]} te salvas "
           f"en el {_p0(s50[1])} de los casos y {t40}")
    champ = (f"Y para entrar en Champions: con {c50[0]} puntos, en el {_p0(c50[1])}; con {c90[0]}, en el {_p0(c90[1])}."
             if c50 and c90 else '')
    link = url + TEMA['releg'] if url else ''
    corto = '\n\n'.join(x for x in (cab, champ, link) if x)
    if x_len(corto) > 280 or len(corto) > 300:
        corto = '\n\n'.join(x for x in (cab, link) if x)
    # Telegram: lo que le falta a cada uno de los que están en la pelea
    N = data['names']; quedan = _faltan(data)

    def falta(meta, equipos):
        xs = [(N[t['id']], meta - t['pts'], quedan.get(t['id'], 0)) for t in equipos if meta > t['pts']]
        return '; '.join(f"{n}, {f} puntos en {q} {'partido' if q == 1 else 'partidos'}" if k == 0 else f"{n}, {f} en {q}"
                         for k, (n, f, q) in enumerate(xs))
    abajo = falta(s90[0], [t for t in data['teams'] if 0.1 <= t['releg'] <= 0.99])
    arriba = falta(c90[0], [t for t in data['teams'] if 0.1 <= t['top4'] <= 0.95]) if c90 else ''
    extra = []
    if abajo:
        extra.append(f"Lo que les falta para llegar a {s90[0]}: {abajo}.")
    if arriba:
        extra.append(f"Y para llegar a {c90[0]}: {arriba}.")
    largo = '\n\n'.join(x for x in (cab, champ, '\n'.join(extra), (f"{ASI['releg']}: {link}" if link else '')) if x)
    return largo, corto, link


def _ord(i):
    return f'{i}º'


def equipo_semana(data, now=None):
    """El equipo que toca: los 20, por orden alfabético, uno cada dos semanas."""
    ids = sorted(data['names'], key=lambda t: _slug(data['names'][t]))
    return ids[(_semana(now) // 2) % len(ids)]


def post_equipo(data, now=None, url='', team=None):
    """(texto largo, texto corto, enlace) de «El equipo de la semana»: dónde acaba y con cuántos puntos."""
    from zoneinfo import ZoneInfo
    tid = team or equipo_semana(data, now)
    tabla = data['teams']  # ya viene ordenada como la clasificación
    i = next((k for k, t in enumerate(tabla) if t['id'] == tid), None)
    if i is None:
        return None
    t = tabla[i]; N = data['names']
    art = ('la ' if tid in FEM else 'el ') + N[tid]
    pos = t['pos']
    top = max(range(len(pos)), key=lambda k: pos[k])
    lo, hi = top, top  # el tramo de puestos más corto que reúne 8 de cada 10 simulaciones
    while sum(pos[lo:hi + 1]) < 0.8:
        if hi + 1 < len(pos) and (lo == 0 or pos[hi + 1] >= pos[lo - 1]):
            hi += 1
        else:
            lo -= 1
    n = f"{data.get('n_sims', 100000):,}".replace(',', '.')
    campeon = 'campeona' if tid in FEM else 'campeón'
    if t['title'] >= 0.5:  # el favorito: lo que importa es el título
        frase = corta = f"es {campeon} {_en(t['title'])}"
    else:
        frase = corta = f"su puesto final más probable es el {_ord(top + 1)} ({_p0(pos[top])})"
        if hi > lo:
            frase += f" y en 8 de cada 10 acaba entre el {_ord(lo + 1)} y el {_ord(hi + 1)}"
    pts = f"Terminaría con entre {t['p10']} y {t['p90']} puntos." if t.get('p10') is not None else ''
    meta = []
    if 0.05 <= t['title'] < 0.5:
        meta.append(f"Es {campeon} {_en(t['title'])}.")
    if 0.05 <= t['top4'] <= 0.95 and len(meta) < 2:
        meta.append(f"Entra en Champions {_en(t['top4'])}.")
    if 0.05 <= t['releg'] and len(meta) < 2:
        meta.append(f"Lo tiene muy difícil: baja a Segunda {_en(t['releg'])}." if t['releg'] > 0.95 else f"Baja a Segunda {_en(t['releg'])}.")
    if not meta and t['title'] < 0.5:
        meta.append(f"Temporada tranquila: la plaza de Champions ({_pc(t['top4'])}) y el descenso ({_pc(t['releg'])}) le quedan lejos."
                    if t['top4'] < 0.05 and t['releg'] < 0.05 else
                    f"Tiene la plaza de Champions muy bien encarrilada: la consigue {_en(t['top4'])}." if t['top4'] > 0.95 else '')
    meta = ' '.join(meta)
    cab = f"Equipo de la semana: {art}, {_ord(i + 1)} con {t['pts']} puntos."
    link = f"{url}equipo/{_slug(N[tid])}.html" if url else ''
    largo_cuerpo = ' '.join(x for x in (f"En las {n} temporadas simuladas, {frase}.", pts, meta) if x)
    for cuerpo in (largo_cuerpo,  # si no cabe en X, se va acortando
                   ' '.join(x for x in (f"En las simulaciones, {frase}.", pts, meta) if x),
                   ' '.join(x for x in (f"En las simulaciones, {frase}.", meta) if x),
                   ' '.join(x for x in (f"En las simulaciones, {corta}.", meta) if x)):
        corto = '\n\n'.join(x for x in (cab, cuerpo, link) if x)
        if x_len(corto) <= 280 and len(corto) <= 300:
            break
    # Telegram: además, su próximo partido
    mad = ZoneInfo('Europe/Madrid')
    prox = next((f for f in data['fixtures'] if tid in (f['h'], f['a']) and f.get('utc') and f.get('status') != 'aplazado'), None)
    sig = ''
    if prox:
        k = dt.datetime.fromisoformat(prox['utc'].replace('Z', '+00:00')).astimezone(mad)
        g = prox['p'][0] if tid == prox['h'] else prox['p'][2]
        sig = (f"Su próximo partido: {N[prox['h']]} – {N[prox['a']]}, el {DIAS[k.weekday()]} {k.day} de {MESES[k.month - 1]} "
               f"a las {k:%H:%M}. Lo gana en el {_p0(g)} de los casos y empata en el {_p0(prox['p'][1])}.")
    largo = '\n\n'.join(x for x in (cab, largo_cuerpo, sig, (f"Todo sobre {art}: {link}" if link else '')) if x)
    return largo, corto, link


# ---------- El partido clave (jueves sin partido) ----------
PRED = {'releg': 'baja a Segunda', 'title': 'gana la Liga', 'top4': 'entra en Champions'}
DUELO = {'releg': 'la permanencia', 'title': 'el título', 'top4': 'la plaza de Champions'}


def _gep(l, st):
    """Probabilidades del equipo si gana, si empata y si pierde."""
    v = l['v']
    return (v[0], v[1], v[2]) if l['team'] == st['h'] else (v[2], v[1], v[0])


def post_clave(data, now=None, url='', dias=5):
    """(texto largo, texto corto, enlace) del partido que más se juega en los próximos días, o None si no hay
    jornada a la vista. Solo cuenta lo que mueve 10 puntos o más (una cifra residual no es noticia)."""
    from zoneinfo import ZoneInfo
    mad = ZoneInfo('Europe/Madrid')
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(mad)
    fx = {}
    for f in data['fixtures']:
        if f.get('utc'):
            k = dt.datetime.fromisoformat(f['utc'].replace('Z', '+00:00')).astimezone(mad)
            if 0 <= (k.date() - now.date()).days <= dias:
                fx[(f['h'], f['a'])] = (k, f)
    cand = sorted(((max(l['swing'] for l in st['key']), st) for st in data.get('stakes') or []
                   if (st['h'], st['a']) in fx and st.get('key')), key=lambda x: -x[0])
    cand = [(w, st) for w, st in cand if w >= 0.1]
    if not cand:
        return None
    N = data['names']
    art = lambda i: ('la ' if i in FEM else 'el ') + N[i]
    Art = lambda i: art(i)[0].upper() + art(i)[1:]

    def frase(l, st):
        g, e, p = _gep(l, st)
        return (f"{Art(l['team'])} {PRED[l['metric']]} en el {_p0(g)} de las simulaciones si gana, "
                f"en el {_p0(e)} si empata y en el {_p0(p)} si pierde.")

    def claves(st):
        """Lo que más se juega en el partido y, si mueve 10 puntos o más, lo del otro equipo."""
        ks = sorted(st['key'], key=lambda l: -l['swing'])
        return ks[0], next((l for l in ks[1:] if l['swing'] >= 0.1 and l['team'] != ks[0]['team']), None)

    _, st = cand[0]
    k, f = fx[(st['h'], st['a'])]
    l1, otro = claves(st)
    duelo = bool(otro) and otro['metric'] == l1['metric']
    partido = f"{N[st['h']]} – {N[st['a']]} ({DIAS[k.weekday()]}, {k:%H:%M})"
    cab = (f"Partido clave de la jornada {f['round']}: {partido}." if f.get('round') else f"Partido clave de los próximos días: {partido}.") \
        + (f" Duelo directo por {DUELO[l1['metric']]}." if duelo else '')
    t1 = frase(l1, st)
    t2 = t2c = ''
    if otro:
        g, e, p = _gep(otro, st)
        if duelo:  # mismo objetivo: basta con las tres cifras, en el mismo orden
            t2 = f"{Art(otro['team'])}, en el {_p0(g)} si gana, el {_p0(e)} si empata y el {_p0(p)} si pierde."
            t2c = f"{Art(otro['team'])}, en el {_p0(g)}, el {_p0(e)} y el {_p0(p)}."
        else:
            t2 = t2c = (f"Y {art(otro['team'])} {PRED[otro['metric']]} en el {_p0(g)} si gana, "
                        f"en el {_p0(e)} si empata y en el {_p0(p)} si pierde.")
    link = url + TEMA[l1['metric']] if url else ''
    for cuerpo in ((t1 + ' ' + t2).strip(), (t1 + ' ' + t2c).strip(), t1):  # solo el equipo que más se juega, si no cabe
        corto = '\n\n'.join(x for x in (cab, cuerpo, link) if x)
        if x_len(corto) <= 280 and len(corto) <= 300:
            break
    mas = []
    for _, st2 in cand[1:3]:
        k2, _f2 = fx[(st2['h'], st2['a'])]
        t = frase(claves(st2)[0], st2)
        mas.append(f"{N[st2['h']]} – {N[st2['a']]} ({DIAS[k2.weekday()]}, {k2:%H:%M}): {t[0].lower()}{t[1:]}")
    largo = '\n\n'.join(x for x in (cab, (t1 + ' ' + t2).strip(), ('También se juega mucho:\n' + '\n'.join(mas)) if mas else '',
                                       (f"{ASI[l1['metric']]}: {link}" if link else '')) if x)
    return largo, corto, link


def red(nombre):
    """¿Publicar en esta red? Hacen falta sus secretos y que REDES (todas, telegram o bluesky) la incluya."""
    solo = (os.environ.get('REDES') or 'todas').strip().lower()
    if solo not in ('todas', 'todos', '') and solo != nombre:
        return False
    if nombre == 'telegram':
        return bool(os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT'))
    if nombre == 'x':
        return all(os.environ.get(k) for k in ('X_API_KEY', 'X_API_SECRET', 'X_ACCESS_TOKEN', 'X_ACCESS_SECRET'))
    return bool(os.environ.get('BSKY_HANDLE') and os.environ.get('BSKY_APP_PASSWORD'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('which', choices=['titulo', 'champions', 'descenso', 'jornada', 'hoy', 'miercoles', 'puntos', 'equipo', 'clave', 'anuncio'])
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    if a.which in ('hoy', 'miercoles', 'puntos', 'equipo', 'clave'):
        return main_texto(a.which, a.dry_run)
    if a.which == 'anuncio':
        return main_anuncio(a.dry_run)
    idx = json.load(open(os.path.join(SHARE, 'index.json')))
    item = next((i for i in idx['items'] if i['file'] == f'{a.which}.png'), None)
    if not item:
        sys.exit(f'No hay imagen «{a.which}» en esta actualización.')
    png = open(os.path.join(SHARE, item['file']), 'rb').read()
    url = (os.environ.get('SITE_URL') or '').rstrip('/') + '/' if os.environ.get('SITE_URL') else ''
    if url:  # cada imagen lleva a la página que responde a esa pregunta
        url += PAGINA.get(a.which, '')
    text = item['text'] + (f'\n{url}' if url else '')
    if len(text) > 300:  # límite de Bluesky
        text = item['text'][:300 - len(url) - 2].rstrip() + '…' + (f'\n{url}' if url else '')
    alt = f"{item['title']}: {item['text']}"
    targets = [r for r in ('telegram', 'bluesky', 'x') if red(r)]
    print(f"Imagen: {item['file']} ({len(png) // 1024} KB) · texto ({len(text)} caracteres):\n{text}")
    if a.dry_run:
        print('Simulación: publicaría en', targets or 'ninguna red (faltan secretos)')
        print('Registro de Bluesky:', json.dumps(bluesky_record(text, {'ref': '…'}, alt, url.rstrip('/') + '/' if url else ''), ensure_ascii=False)[:400])
        return
    if not targets:
        print('Sin secretos de redes: no publico nada.'); return
    if 'telegram' in targets:
        telegram(os.environ['TELEGRAM_TOKEN'], os.environ['TELEGRAM_CHAT'], text, png); print('Publicado en Telegram')
    if 'bluesky' in targets:
        bluesky(os.environ['BSKY_HANDLE'], os.environ['BSKY_APP_PASSWORD'], text, png, alt, url); print('Publicado en Bluesky')
    if 'x' in targets:  # sin enlace
        x_post(x_fit(item['text']), png); print('Publicado en X')


def post_hoy(data, now=None, url=''):
    """(texto largo, texto corto, enlace) de «Hoy en LaLiga», o None si hoy no hay partidos."""
    text = hoy_text(data, now, url)
    return (text, hoy_corto(data, now, url), enlace_hoy(_hoy(data, now)[2], url)) if text else None


def post_anuncio(url=''):
    """(texto de Telegram, de Bluesky, de X, texto alternativo, enlace, imagen) de la novedad de pipeline/anuncio/."""
    d = os.path.join(ROOT, 'pipeline', 'anuncio')
    a = json.load(open(os.path.join(d, 'anuncio.json'), encoding='utf-8'))
    link = url + a['enlace'] if url else ''
    largo = '\n\n'.join(x for x in (a['largo'] + (f' {link}' if link else ''), a.get('cierre')) if x)
    corto = '\n\n'.join(x for x in (a['corto'], link) if x)
    return largo, corto, a['x'], a['alt'], link, open(os.path.join(d, 'anuncio.png'), 'rb').read()


def main_anuncio(dry):
    """Publica la novedad de pipeline/anuncio/ (imagen y texto) en las redes que toquen."""
    url = (os.environ.get('SITE_URL') or '').rstrip('/') + '/' if os.environ.get('SITE_URL') else ''
    largo, corto, x, alt, link, png = post_anuncio(url)
    print(f'Imagen: {len(png) // 1024} KB\n\nTelegram ({len(largo)} caracteres):\n{largo}\n\n'
          f'Bluesky ({len(corto)} caracteres):\n{corto}\n\nX ({x_len(x)} caracteres):\n{x}')
    if dry:
        return
    if red('telegram'):
        telegram(os.environ['TELEGRAM_TOKEN'], os.environ['TELEGRAM_CHAT'], largo, png); print('Publicado en Telegram')
    if red('bluesky'):
        bluesky(os.environ['BSKY_HANDLE'], os.environ['BSKY_APP_PASSWORD'], corto, png, alt, link); print('Publicado en Bluesky')
    if red('x'):  # con enlace y sin imagen: así X enseña la vista previa de la página como una foto que se pulsa
        x_post(x); print('Publicado en X')


SIN = {'hoy': 'Hoy no hay partidos', 'puntos': 'Aún no hay datos de los puntos que hacen falta',
       'equipo': 'No encuentro el equipo de la semana', 'clave': 'No hay ningún partido en los próximos días que mueva 10 puntos o más'}
POSTS_TEXTO = {'hoy': post_hoy, 'puntos': post_puntos, 'equipo': post_equipo, 'clave': post_clave}


def main_texto(which, dry):
    """Publica un texto sin imagen: «hoy», «miercoles» («puntos» o «equipo») o «clave»."""
    data = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    url = (os.environ.get('SITE_URL') or '').rstrip('/') + '/' if os.environ.get('SITE_URL') else ''
    if which == 'miercoles':
        which = miercoles()
        print(f'Este miércoles toca: {which}')
    r = POSTS_TEXTO[which](data, url=url)
    if not r:
        print(f'{SIN[which]}: no publico nada.'); return
    text, corto, enlace = r
    print(f'Telegram ({len(text)} caracteres):\n{text}\n\nBluesky y X ({len(corto)} caracteres; {x_len(corto)} para X):\n{corto}')
    if dry:
        return
    if red('telegram'):
        telegram_text(os.environ['TELEGRAM_TOKEN'], os.environ['TELEGRAM_CHAT'], text); print('Publicado en Telegram')
    if red('bluesky'):  # cabe en X, para poder copiarlo tal cual
        bluesky(os.environ['BSKY_HANDLE'], os.environ['BSKY_APP_PASSWORD'], corto, url=enlace if enlace and enlace in corto else '')
        print('Publicado en Bluesky')
    if red('x'):  # sin enlace
        x_post(corto[:-len(enlace)].rstrip().rstrip(':') if enlace and corto.endswith(enlace) else corto); print('Publicado en X')


if __name__ == '__main__':
    main()
