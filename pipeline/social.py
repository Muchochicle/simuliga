"""Publica una imagen de site/share/ con su texto en Telegram, Bluesky y/o X.

Solo publica en las redes cuyos secretos existan (si no hay ninguno, no hace nada):
  TELEGRAM_TOKEN + TELEGRAM_CHAT   bot de Telegram y canal (p. ej. @simuliga)
  BSKY_HANDLE + BSKY_APP_PASSWORD  cuenta de Bluesky y una contraseña de aplicación
  X_API_KEY + X_API_SECRET + X_ACCESS_TOKEN + X_ACCESS_SECRET
                                   app de X (console.x.com, pago por uso) con permiso de lectura y escritura.
                                   En X no se ponen enlaces: un post con enlace cuesta unas 13 veces más.
  SITE_URL                         dirección de la web, para añadirla al texto
Uso: python pipeline/social.py titulo            (titulo, champions, descenso, jornada u hoy)
     «hoy» es un texto sin imagen con los partidos del día, sus probabilidades y lo que más está en juego.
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


def hoy_text(data, now=None, url=''):
    """Partidos de hoy (hora de Madrid) con su 1X2 y lo que más se juega. None si hoy no hay partidos."""
    from zoneinfo import ZoneInfo
    mad = ZoneInfo('Europe/Madrid')
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(mad)
    N = data['names']
    today = []
    for f in data['fixtures']:
        if f.get('utc'):
            k = dt.datetime.fromisoformat(f['utc'].replace('Z', '+00:00')).astimezone(mad)
            if k.date() == now.date():
                today.append((k, f))
    if not today:
        return None
    today.sort(key=lambda x: x[0])
    lines = [f"Hoy en LaLiga · {DIAS[now.weekday()]} {now.day} de {MESES[now.month - 1]}", '']
    for k, f in today:
        lines.append(f"{k:%H:%M} {N[f['h']]} – {N[f['a']]}: {_p0(f['p'][0])} · {_p0(f['p'][1])} · {_p0(f['p'][2])}")
    lines.append('(gana el local · empate · gana el visitante)')
    pairs = {(f['h'], f['a']) for _, f in today}
    best = max(((l, st) for st in data.get('stakes') or [] if (st['h'], st['a']) in pairs for l in st.get('key', [])),
               key=lambda x: x[0]['swing'], default=None)
    if best:
        l, st = best
        art = lambda i: ('la ' if i in FEM else 'el ') + N[i]
        de = lambda i: ('de la ' if i in FEM else 'del ') + N[i]
        que, verbo = {'releg': ('el descenso', 'Baja'), 'title': ('el título', 'Gana la Liga'), 'top4': ('la Champions', 'Entra en Champions')}[l['metric']]
        lines += ['', f"Lo que más está en juego: {que} {de(l['team'])}. {verbo} en el {_p0(l['v'][0])} de las temporadas simuladas "
                      f"si gana {art(st['h'])}, en el {_p0(l['v'][1])} si empatan y en el {_p0(l['v'][2])} si gana {art(st['a'])}."]
    if url:
        lines += ['', f'Marcadores más probables y lo que se juega cada equipo: {url}partido/']
    return '\n'.join(lines)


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
    ap.add_argument('which', choices=['titulo', 'champions', 'descenso', 'jornada', 'hoy'])
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    if a.which == 'hoy':
        return main_hoy(a.dry_run)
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


def main_hoy(dry):
    data = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    url = (os.environ.get('SITE_URL') or '').rstrip('/') + '/' if os.environ.get('SITE_URL') else ''
    text = hoy_text(data, url=url)
    if not text:
        print('Hoy no hay partidos: no publico nada.'); return
    print(text)
    if dry:
        return
    if red('telegram'):
        telegram_text(os.environ['TELEGRAM_TOKEN'], os.environ['TELEGRAM_CHAT'], text); print('Publicado en Telegram')
    if red('bluesky'):
        short = text.split('\n\nLo que más')[0]  # Bluesky admite 300 caracteres: solo los partidos
        enlace = url + 'partido/' if url else ''  # los pronósticos de cada partido
        if len(short) + len(enlace) + 2 > 300:
            short = '\n'.join(short.split('\n')[:6])
        bluesky(os.environ['BSKY_HANDLE'], os.environ['BSKY_APP_PASSWORD'], short + (f'\n\n{enlace}' if enlace else ''), url=enlace)
        print('Publicado en Bluesky')
    if red('x'):  # solo los partidos, sin enlace
        x_post(x_fit(text.split('\n\nLo que más')[0].split('\n\nMarcadores')[0])); print('Publicado en X')


if __name__ == '__main__':
    main()
