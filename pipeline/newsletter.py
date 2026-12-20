"""Newsletter semanal de Simuliga: cómo queda LaLiga, lo que ha cambiado en 7 días, los resultados de la
semana con lo que decía el modelo y los partidos que vienen. Se envía con Brevo (plan gratuito).

Necesita (en GitHub: secreto BREVO_API_KEY y variables BREVO_LIST_ID y BREVO_SENDER_EMAIL):
  BREVO_API_KEY        clave de la API de Brevo
  BREVO_LIST_ID        número de la lista de suscriptores
  BREVO_SENDER_EMAIL   remitente verificado en Brevo (p. ej. hola@simuliga.es)
  BREVO_SENDER_NAME    opcional, «Simuliga» por defecto
  SITE_URL             dirección de la web
Sin ellos no envía nada. Lo lanza el vigilante los martes por la mañana, vía «Publicar en redes» (el lunes suele haber partido).

Uso: python pipeline/newsletter.py --dry-run [salida.html]   (genera el correo sin enviarlo)
     python pipeline/newsletter.py                           (lo envía)
"""
from __future__ import annotations
import argparse, datetime as dt, html, json, os, sys, urllib.error, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from temas import art, corto, de, num, lista, hace_una_semana, evolucion, TEMAS  # noqa: E402
from pages import fecha, slug  # noqa: E402

MAD = ZoneInfo('Europe/Madrid')
API = 'https://api.brevo.com/v3'
# Colores de la marca: azul marino y amarillo; un color por pregunta (campeón azul, Champions verde, descenso naranja)
INK, MUT, RULE, GREEN, BAND, BRAND = '#0A1B3D', '#4A5A7A', '#E3E8F2', '#1F4FBF', '#0A1B3D', '#FFD23F'
COLOR = {'title': '#257DE0', 'top4': '#00B894', 'releg': '#F47230'}
LOGO = ('<table role="presentation" cellpadding="0" cellspacing="0" style="display:inline-table;vertical-align:middle;margin-right:8px"><tr>'
        + ''.join(f'<td style="vertical-align:bottom;padding-right:{r}px"><div style="width:6px;height:{h}px;background:{BRAND};border-radius:2px;font-size:0;line-height:0">&nbsp;</div></td>'
                  for h, r in ((9, 3), (15, 3), (21, 0))) + '</tr></table>')
QUE = {'title': 'ganar la Liga', 'top4': 'entrar en Champions', 'releg': 'bajar'}


def e(x):
    return html.escape(str(x))


def barra(p, color=GREEN):
    w = max(1, round(100 * p))
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse"><tr>'
            f'<td style="background:{color};height:6px;width:{w}%;border-radius:3px"></td><td style="height:6px"></td></tr></table>')


def tabla(teams, metric, base, wk, n_max):
    filas = []
    for t in teams[:n_max]:
        dlt = ''
        if wk is not None:
            d = 100 * (t[metric] - wk.get(t['id'], 0))
            if abs(d) >= 0.05:
                dlt = f'<span style="color:{MUT};font-size:13px">{"+" if d > 0 else "−"}{num(abs(d))}</span>'
        filas.append(
            f'<tr><td style="padding:6px 0;border-bottom:1px solid {RULE}"><a href="{base}equipo/{slug(t["name"])}.html" style="color:{INK};text-decoration:none">{e(t["name"])}</a>'
            f'<div style="margin-top:4px">{barra(t[metric], COLOR.get(metric, GREEN))}</div></td>'
            f'<td align="right" style="padding:6px 0 6px 12px;border-bottom:1px solid {RULE};white-space:nowrap"><b>{corto(t[metric])}</b></td>'
            f'<td align="right" style="padding:6px 0 6px 12px;border-bottom:1px solid {RULE};white-space:nowrap;width:44px">{dlt}</td></tr>')
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;font-size:15px">{"".join(filas)}</table>'


def seccion(titulo, cuerpo, link=None, base='', texto='Ver la tabla completa y la evolución'):
    mas = f'<p style="margin:8px 0 0;font-size:14px"><a href="{base}{link}" style="color:{GREEN}">{texto}</a></p>' if link else ''
    return f'<h2 style="font-size:20px;font-weight:800;letter-spacing:-.01em;margin:30px 0 8px;color:{INK}">{titulo}</h2>{cuerpo}{mas}'


def build(data, rows, base, now=None):
    """Devuelve (asunto, html) del correo de esta semana."""
    now = now or dt.datetime.now(dt.timezone.utc)
    T = data['teams']; N = data['names']; by = {t['id']: t for t in T}
    ev = evolucion(data)
    rk = {m: sorted(T, key=lambda t: -t[m]) for m in TEMAS}
    lead = rk['title'][0]
    up = fecha(data['updated'])
    subject = f"{art(lead, True)}, campeón en el {corto(lead['title'])} de las simulaciones: así queda LaLiga"
    pre = ('Descenso: ' + ', '.join(f"{t['name']} {corto(t['releg'])}" for t in rk['releg'][:3])
           + ' · Champions: ' + ', '.join(f"{t['name']} {corto(t['top4'])}" for t in rk['top4'] if 0.05 <= t['top4'] < 0.95)[:120])

    partes = []
    # lo que más ha cambiado en 7 días
    cambios = []
    for m in TEMAS:
        wd, wk = hace_una_semana(ev, m, data['updated'])
        if wk is None:
            continue
        for t in T:
            d = t[m] - wk.get(t['id'], 0)
            if abs(d) >= 0.03:
                cambios.append((abs(d), t, m, wk.get(t['id'], 0)))
    cambios.sort(key=lambda x: -x[0])
    if cambios:
        items = ''.join(f"<li style=\"margin:4px 0\">{e(art(t, True))}: sus opciones de {QUE[m]} pasan del {corto(antes)} al {corto(t[m])}.</li>"
                        for _, t, m, antes in cambios[:5])
        partes.append(seccion('Lo que se movió esta semana', f'<ul style="padding-left:20px;margin:0;font-size:15px">{items}</ul>'))

    # resultados de los últimos 7 días con lo que decía el modelo
    hoy = now.astimezone(MAD).date()
    recientes = [r for r in rows if r.get('result') and r.get('date') and (hoy - dt.date.fromisoformat(r['date'])).days <= 7]
    if recientes:
        def prob_res(r):
            hg, ag = r['result']; o = 0 if hg > ag else 1 if hg == ag else 2
            return r['p'][o]
        sorpresa = min(recientes, key=prob_res)
        lis = ''.join(f"<li style=\"margin:3px 0\">{e(N.get(r['h'], r['h']))} {r['result'][0]}-{r['result'][1]} {e(N.get(r['a'], r['a']))}"
                      f" <span style=\"color:{MUT}\">· {round(100 * prob_res(r))} % según el modelo</span></li>"
                      for r in sorted(recientes, key=lambda r: r.get('utc') or r['date']))
        sp = prob_res(sorpresa)
        txt = (f'<p style="margin:10px 0 0;font-size:15px">La sorpresa: {e(N.get(sorpresa["h"]))} {sorpresa["result"][0]}-{sorpresa["result"][1]} '
               f'{e(N.get(sorpresa["a"]))}, un desenlace al que el modelo solo daba un {corto(sp)}.</p>') if sp < 0.3 else ''
        partes.append(seccion('Los resultados de la semana', f'<ul style="padding-left:20px;margin:0;font-size:15px">{lis}</ul>{txt}'))

    # tablas
    for m, titulo, nmax in (('title', '¿Quién gana la Liga?', 4), ('top4', '¿Quién va a la Champions?', 7), ('releg', '¿Quién baja a Segunda?', 6)):
        _, wk = hace_una_semana(ev, m, data['updated'])
        teams = [t for t in rk[m] if t[m] >= 0.005] or rk[m][:3]
        partes.append(seccion(titulo, tabla(teams, m, base, wk, nmax), f"{TEMAS[m]['dir']}/", base))

    # lo que viene
    prox = sorted([f for f in data.get('fixtures') or [] if f.get('utc') and f.get('p')
                   and dt.datetime.fromisoformat(f['utc'].replace('Z', '+00:00')) > now], key=lambda f: f['utc'])[:10]
    if prox:
        filas = ''.join(
            f'<tr><td style="padding:5px 0;border-bottom:1px solid {RULE};font-size:14px">'
            f'<span style="color:{MUT}">{e(f.get("when", ""))}</span><br>{e(N.get(f["h"]))} – {e(N.get(f["a"]))}</td>'
            f'<td align="right" style="padding:5px 0 5px 10px;border-bottom:1px solid {RULE};white-space:nowrap;font-size:14px">'
            f'{round(100*f["p"][0])} · {round(100*f["p"][1])} · {round(100*f["p"][2])}</td></tr>' for f in prox)
        clave = ''
        st = [(k['swing'], s, k) for s in data.get('stakes') or [] for k in (s.get('key') or [])]
        if st:
            sw, s, k = max(st, key=lambda x: x[0]); t = by[k['team']]
            clave = (f'<p style="margin:10px 0 0;font-size:15px">El partido con más en juego: <b>{e(N[s["h"]])} – {e(N[s["a"]])}</b>. '
                     f'Las opciones {e(de(t))} de {QUE[k["metric"]]} van del {corto(min(k["v"]))} al {corto(max(k["v"]))} según el resultado.</p>')
        partes.append(seccion('Lo que viene',
                              f'<p style="margin:0 0 6px;color:{MUT};font-size:13px">Probabilidades en %: gana el local · empate · gana el visitante</p>'
                              f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse">{filas}</table>{clave}',
                              'partido/', base, 'Ver el pronóstico de cada partido'))

    boton = (f'<a href="{base}" style="display:inline-block;background:{BRAND};color:{BAND};text-decoration:none;font-weight:700;'
             f'padding:11px 18px;border-radius:999px;margin:6px 8px 0 0">Ver la Liga en directo</a>'
             f'<a href="https://t.me/simuliga" style="display:inline-block;border:1px solid {RULE};color:{INK};text-decoration:none;'
             f'font-weight:600;padding:10px 16px;border-radius:999px;margin:6px 8px 0 0">Avisos en Telegram</a>'
             f'<a href="https://x.com/simuliga_es" style="display:inline-block;border:1px solid {RULE};color:{INK};text-decoration:none;'
             f'font-weight:600;padding:10px 16px;border-radius:999px;margin:6px 0 0">Síguenos en X</a>')
    body = (
        f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        f'<title>{e(subject)}</title></head><body style="margin:0;background:#F4F6FA;font-family:Inter,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:{INK}">'
        f'<div style="display:none;max-height:0;overflow:hidden">{e(pre)}</div>'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:16px">'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#fff;border-radius:16px">'
        f'<tr><td style="background:{BAND};color:#fff;padding:20px 24px;border-radius:16px 16px 0 0">'
        f'<div style="margin-bottom:6px">{LOGO}<span style="font-family:Archivo,\'Arial Black\',Arial,sans-serif;font-size:24px;font-weight:900;letter-spacing:-.5px;vertical-align:middle">simuliga</span></div>'
        f'<div style="color:#B9C4DD;font-size:14px">LaLiga a {e(up)} · '
        f'{data.get("matches_played", 0)} partidos jugados, {data.get("matches_left", 0)} por jugar · 100.000 temporadas simuladas</div></td></tr>'
        f'<tr><td style="padding:8px 24px 24px">'
        f'<p style="font-size:18px;margin:18px 0 0">{e(art(lead, True))} gana la Liga en el <b>{corto(lead["title"])}</b> de las temporadas simuladas. '
        f'Por abajo, {e(lista(art(t) + " (" + corto(t["releg"]) + ")" for t in rk["releg"][:3]))} son hoy los más cerca de bajar.</p>'
        f'{"".join(partes)}<div style="margin-top:26px">{boton}</div></td></tr>'
        f'<tr><td style="padding:16px 24px 22px;border-top:1px solid {RULE};color:{MUT};font-size:12px;line-height:1.5">'
        f'Recibes este correo porque te suscribiste a la newsletter de Simuliga. Las probabilidades son estimaciones de un modelo '
        f'estadístico, no recomendaciones de apuesta. <a href="{{{{ unsubscribe }}}}" style="color:{MUT}">Darme de baja</a> · <a href="{base}privacidad/" style="color:{MUT}">Privacidad</a></td></tr>'
        f'</table></td></tr></table></body></html>')
    return subject, body


def brevo(path, key, payload=None, method='GET'):
    req = urllib.request.Request(API + path, data=json.dumps(payload).encode() if payload is not None else None, method=method,
                                 headers={'api-key': key, 'accept': 'application/json', 'content-type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
        return json.loads(raw) if raw else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', nargs='?', const='-', default=None)
    a = ap.parse_args()
    data = json.load(open(os.path.join(ROOT, 'site', 'data.json')))
    try:
        rows = json.load(open(os.path.join(ROOT, 'site', 'predictions.json')))
    except Exception:
        rows = []
    base = (os.environ.get('SITE_URL') or 'https://simuliga.es/').rstrip('/') + '/'
    subject, body = build(data, rows, base)
    if a.dry_run is not None:
        if a.dry_run == '-':
            print(subject); print(len(body), 'caracteres de HTML')
        else:
            open(a.dry_run, 'w', encoding='utf-8').write(body); print(subject, '->', a.dry_run)
        return
    key = os.environ.get('BREVO_API_KEY'); lst = os.environ.get('BREVO_LIST_ID'); sender = os.environ.get('BREVO_SENDER_EMAIL')
    if not (key and lst and sender):
        print('Newsletter sin configurar (faltan BREVO_API_KEY, BREVO_LIST_ID o BREVO_SENDER_EMAIL): no envío nada.')
        return
    name = f"Semanal {data['updated']}"
    try:  # no repetir: si ya hay una campaña con este nombre, no se envía otra
        prev = brevo('/emailCampaigns?limit=20&sort=desc', key).get('campaigns') or []
        if any(c.get('name') == name for c in prev):
            print('Ya se envió la newsletter de', data['updated']); return
        info = brevo(f'/contacts/lists/{int(lst)}', key)  # sin suscriptores, Brevo no deja enviar: se espera a la semana siguiente
        if not (info.get('uniqueSubscribers') or info.get('totalSubscribers')):
            print('La lista de la newsletter aún no tiene suscriptores: no envío nada esta semana.'); return
        c = brevo('/emailCampaigns', key, {
            'name': name, 'subject': subject, 'htmlContent': body,
            'sender': {'name': os.environ.get('BREVO_SENDER_NAME') or 'Simuliga', 'email': sender},
            'recipients': {'listIds': [int(lst)]}, 'inlineImageActivation': False}, 'POST')
        brevo(f"/emailCampaigns/{c['id']}/sendNow", key, method='POST')
        print('Newsletter enviada:', subject)
    except urllib.error.HTTPError as ex:
        print('Brevo respondió', ex.code, ex.read().decode()[:300])
        sys.exit(1)


if __name__ == '__main__':
    main()
