"""Páginas estáticas por equipo para buscadores -> site/equipo/<club>.html y site/equipo/index.html

Cada página tiene su propio título y descripción con las cifras del día, se lee sin JavaScript
y enlaza a la web en directo. Lo llama build.py tras cada actualización.
"""
from __future__ import annotations
import html, json, os, unicodedata, urllib.parse

MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
FEM = {'RSO'}
X_USER = 'simuliga_es'  # cuenta de X: «vía @simuliga_es» al compartir

CSS = """@font-face{font-family:Archivo;font-weight:100 900;font-display:swap;src:url(../fonts/Archivo.woff2) format("woff2")}
@font-face{font-family:Inter;font-weight:100 900;font-display:swap;src:url(../fonts/Inter.woff2) format("woff2")}
:root{color-scheme:light dark;--bg:light-dark(#F4F6FA,#08122B);--card:light-dark(#fff,#0F1C3F);--ink:light-dark(#0A1B3D,#E8EDF7);--mut:light-dark(#4A5A7A,#A7B3CC);--rule:light-dark(#E3E8F2,#22305A);--soft:light-dark(#EEF2F8,#17244A);--heat:light-dark(#257de0,#338ced);--band:#0A1B3D;--acc:light-dark(#1F4FBF,#8FB0FF);--mt:light-dark(#257de0,#338ced);--m4:light-dark(#00b894,#00a888);--mr:light-dark(#f47230,#e76624)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 Inter,system-ui,sans-serif}
a{color:var(--acc);text-decoration-thickness:from-font;text-underline-offset:.2em}::selection{background:#FFD23F;color:#0A1B3D}header{background:var(--band);color:#fff;padding:14px max(4vw,12px) 16px}
.hw{max-width:1100px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:6px 24px}
.logo{display:inline-flex;align-items:center;gap:8px;text-decoration:none;color:#fff}.logo b{font:900 24px Archivo,Inter,sans-serif;letter-spacing:-.03em}
header nav{display:flex;flex-wrap:wrap;gap:2px 18px}header nav a{color:#B9C4DD;text-decoration:none;font-weight:600;font-size:15px;padding:8px 0}header nav a:hover{color:#fff}
main{max-width:860px;margin:16px auto 32px;padding:clamp(18px,4vw,36px);background:var(--card);border-radius:18px}
h1,h2,h3{font-family:Archivo,Inter,sans-serif;letter-spacing:-.02em}
h1{font-size:clamp(28px,5vw,40px);font-weight:800;line-height:1.08;margin:8px 0 0;text-wrap:balance}h2{font-size:24px;font-weight:800;line-height:1.15;margin:32px 0 8px}
.k{display:grid;grid-template-columns:repeat(auto-fit,minmax(9em,1fr));gap:10px;margin:20px 0}
.k div{background:var(--soft);border-radius:12px;padding:10px 12px}.k b{display:block;font:800 28px/1.15 Archivo,Inter,sans-serif;font-variant-numeric:tabular-nums}.k span{color:var(--mut);font-size:14px}
table{border-collapse:collapse;width:100%}td,th{padding:6px 8px;border-bottom:1px solid var(--rule);text-align:left}th{color:var(--mut);font-size:14px;font-weight:600}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.bar{display:inline-block;height:8px;background:var(--heat);border-radius:4px;vertical-align:middle}
.shx{display:flex;flex-wrap:wrap;align-items:center;gap:6px 18px;margin:4px 0 8px}
.xb{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 18px;border:1.5px solid var(--ink);border-radius:999px;color:var(--ink);font-weight:700;font-size:15px;text-decoration:none}
.xb:hover{background:var(--soft)}.xb svg{flex:none}
.tgp{margin-top:22px;padding:12px 14px;background:var(--soft);border-radius:12px;font-size:15px}.tgp a{font-weight:600}
.cta{display:inline-block;margin-top:18px;padding:12px 18px;background:var(--band);color:#fff;border-radius:10px;text-decoration:none;font-weight:700}
footer{color:var(--mut);font-size:14px;border-top:1px solid var(--rule);margin-top:40px;padding-top:12px}
ul.eq{columns:2;padding-left:18px}
.tw{overflow-x:auto}.bw{width:55%}
@media(max-width:700px){header nav{flex-wrap:nowrap;overflow-x:auto;white-space:nowrap;width:100%;scrollbar-width:none;-webkit-mask-image:linear-gradient(to right,#000 calc(100% - 48px),transparent);mask-image:linear-gradient(to right,#000 calc(100% - 48px),transparent)}header nav a{flex:none}header nav::after{content:"";flex:none;width:30px}}
@media(max-width:520px){body{font-size:16px}main{margin:10px 8px 24px;border-radius:16px}td,th{padding:5px 4px}ul.eq{columns:1}}"""

LOGO = ('<svg width="24" height="24" viewBox="0 0 26 26" aria-hidden="true"><rect x="1" y="15" width="6" height="10" rx="1.5" fill="#FFD23F"/>'
        '<rect x="10" y="8" width="6" height="17" rx="1.5" fill="#FFD23F"/><rect x="19" y="1" width="6" height="24" rx="1.5" fill="#FFD23F"/></svg>')
XLOGO = ('<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true"><path d="M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.638 7.584H.474l8.6-9.83L0 1.154h7.594l5.243 6.932ZM17.61 20.644h2.039L6.486 3.24H4.298Z" fill="currentColor"/></svg>')
ICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%230A1B3D'/%3E"
        "%3Crect x='12' y='36' width='10' height='16' rx='2' fill='%23FFD23F'/%3E%3Crect x='27' y='24' width='10' height='28' rx='2' fill='%23FFD23F'/%3E"
        "%3Crect x='42' y='12' width='10' height='40' rx='2' fill='%23FFD23F'/%3E%3C/svg%3E")


def slug(name):
    s = ''.join(c for c in unicodedata.normalize('NFD', name.lower()) if unicodedata.category(c) != 'Mn')
    return '-'.join(''.join(c if c.isalnum() else ' ' for c in s).split())


def pct(p):
    if p <= 0:
        return '0 %'
    if p < 0.001:
        return 'menos del 0,1 %'
    if 0.999 < p < 1:
        return 'más del 99,9 %'
    return f'{100 * p:.1f} %'.replace('.', ',')


def fecha(iso):
    y, m, d = map(int, iso.split('-'))
    return f'{d} de {MESES[m - 1]} de {y}'


def art(t):
    return ('la ' if t['id'] in FEM else 'el ') + t['name']


def headline(t, best):
    """Las dos cifras que más importan para este equipo."""
    parts = []
    if t['title'] >= 0.01:
        parts.append(f"{pct(t['title'])} de ganar la Liga")
    if 0.01 <= t['top4'] < 0.99 and t['title'] < 0.5:
        parts.append(f"{pct(t['top4'])} de entrar en Champions")
    if t['releg'] >= 0.01:
        parts.append(f"{pct(t['releg'])} de descender")
    if not parts:
        parts.append(f"lo más probable es que acabe {best}.º")
    return ' y '.join(parts[:2])


def recorta(text, limit=200):
    """Texto para compartir: cabe en un post de X junto al enlace (23) y «vía @simuliga_es»."""
    text = ' '.join(text.split())
    if len(text) <= limit:
        return text
    corte = text[:limit - 1]
    for sep in ('. ', '; ', ', '):
        i = corte.rfind(sep)
        if i > limit // 2:
            return corte[:i + 1].rstrip(',;') if sep == '. ' else corte[:i] + '…'
    return corte.rstrip() + '…'


def compartir_x(text, url):
    """Botón «Compartir en X»: post ya escrito, con el enlace y «vía @simuliga_es». Solo en las páginas de equipo
    (decisión del 20/12: no en todas partes, para no cargar la web)."""
    # related: tras publicar, X propone seguir a @simuliga_es.
    q = urllib.parse.urlencode({'text': recorta(text), 'url': url, 'via': X_USER, 'related': X_USER},
                               quote_via=urllib.parse.quote)
    return f'<p class="shx"><a class="xb" href="https://x.com/intent/tweet?{html.escape(q)}" target="_blank" rel="noopener">{XLOGO}Compartir en X</a></p>'


def page(title, desc, body, canonical='', image='', share=''):
    e = html.escape
    sh = compartir_x(share, canonical) if share and canonical else ''
    body = body.replace('<!--compartir-->', sh) if '<!--compartir-->' in body else body + sh
    img = (f'<meta property="og:image" content="{e(image)}"><meta property="og:image:width" content="1080"><meta property="og:image:height" content="1350">'
           '<meta name="twitter:card" content="summary_large_image">') if image else ''
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:type" content="article">
{img}
{f'<link rel="canonical" href="{e(canonical)}">' if canonical else ''}
<meta name="theme-color" content="#0A1B3D"><link rel="icon" href="{ICON}">
<link rel="preload" href="../fonts/Archivo.woff2" as="font" type="font/woff2" crossorigin>
<style>{CSS}</style></head><body>
<header><div class="hw"><a class="logo" href="../" aria-label="Simuliga, portada">{LOGO}<b>simuliga</b></a><nav aria-label="Secciones"><a href="../#jornada">La jornada</a><a href="../partido/">Pronósticos</a><a href="../equipo/">Equipos</a><a href="../quien-gana-la-liga/">¿Quién gana?</a><a href="../quien-va-a-la-champions/">¿Champions?</a><a href="../quien-baja-a-segunda/">¿Quién baja?</a></nav></div></header>
<main>{body}
<p class="tgp"><a href="https://t.me/simuliga" rel="noopener">Avisos en Telegram</a>: te escribimos cuando un resultado cambia de verdad la lucha por el título, la Champions o el descenso.</p><!--newsletter-->
<footer>Simuliga: 100.000 temporadas simuladas con un modelo de goles y goles esperados (xG). Probabilidades informativas, no recomendaciones de apuesta. <a href="../privacidad/">Privacidad</a> · Contacto: <a href="mailto:hola@simuliga.es">hola@simuliga.es</a><br><small>Football data provided by the <a href="https://www.football-data.org" rel="noopener">Football-Data.org</a> API · xG: Understat</small></footer>
</main></body></html>
"""


def generate(data, site_dir, site_url=''):
    out = os.path.join(site_dir, 'equipo'); os.makedirs(out, exist_ok=True)
    T = data['teams']; N = data['names']; up = fecha(data['updated']); season = data.get('season', '')
    e = html.escape
    for i, t in enumerate(T):
        pos = i + 1; best = t['pos'].index(max(t['pos'])) + 1
        name = t['name']
        title = f"{name}: probabilidad de ganar la Liga, Champions y descenso | Simuliga"
        desc = (f"{name} es {pos}.º con {t['pts']} puntos. Según 100.000 temporadas simuladas: campeón {pct(t['title'])}, "
                f"top 4 {pct(t['top4'])}, descenso {pct(t['releg'])}. Actualizado el {up}.")
        fx = sorted([f for f in data['fixtures'] if t['id'] in (f['h'], f['a'])], key=lambda f: f.get('utc') or f.get('date') or '9')
        rows = []
        for f in fx[:6]:
            home = f['h'] == t['id']; p = f['p'] if home else [f['p'][2], f['p'][1], f['p'][0]]
            rival = N[f['a'] if home else f['h']]
            when = fecha(f['date']) if f.get('date') and f.get('status') != 'aplazado' else 'por fijar'
            vs = f"{'' if home else 'en '}{e(rival)}{' (casa)' if home else ''}"
            if f.get('when') and f.get('utc'):  # el de la próxima jornada enlaza a su página de pronóstico
                vs = f'<a href="../partido/{slug(N[f["h"]])}-{slug(N[f["a"]])}.html">{vs}</a>'
            rows.append(f"<tr><td>{e(when)}</td><td>{vs}</td>"
                        + ''.join(f'<td class="n">{round(100 * v)} %</td>' for v in p) + '</tr>')
        top_pos = sorted(range(20), key=lambda k: -t['pos'][k])[:5]
        dist = ''.join(f'<tr><td>{k + 1}.º</td><td class="bw"><span class="bar" style="width:{max(2, round(100 * t["pos"][k] / max(t["pos"])))}%"></span></td><td class="n">{pct(t["pos"][k])}</td></tr>'
                       for k in sorted(top_pos))
        body = f"""<p style="color:var(--mut);margin:0">LaLiga {e(season)} · actualizado el {e(up)}</p>
<h1>{e(name)}: {e(headline(t, best))}</h1>
<p>{e(art(t)[0].upper() + art(t)[1:])} es {pos}.º con {t['pts']} puntos en {t['pj']} partidos. Hemos jugado el resto de la temporada 100.000 veces con un modelo de goles y goles esperados: termina con unos {str(t['xpts']).replace('.', ',')} puntos (entre {t['p10']} y {t['p90']} en el 80 % de las simulaciones) y su puesto más probable es el {best}.º.</p>
<div class="k"><div><b>{pct(t['title'])}</b><span>Campeón</span></div><div><b>{pct(t['top4'])}</b><span>Top 4 (Champions)</span></div><div><b>{pct(t['releg'])}</b><span>Descenso</span></div><div><b>{str(t['xgf']).replace('.', ',')} / {str(t['xga']).replace('.', ',')}</b><span>Goles esperados a favor / en contra por partido</span></div></div>
<!--compartir-->
<h2>Sus puestos finales más probables</h2><div class="tw"><table>{dist}</table></div>
<h2>Próximos partidos</h2>
<div class="tw"><table><tr><th>Fecha</th><th>Rival</th><th class="n">Gana</th><th class="n">Empata</th><th class="n">Pierde</th></tr>{''.join(rows)}</table></div>
<a class="cta" href="../#equipo-{t['id'].lower()}">Ver {e(name)} en directo, con su evolución y el simulador</a>
<h2>Otros equipos</h2><ul class="eq">{''.join(f'<li><a href="{slug(x["name"])}.html">{e(x["name"])}</a></li>' for x in T if x is not t)}</ul>"""
        canon = f"{site_url.rstrip('/')}/equipo/{slug(name)}.html" if site_url else ''
        # vista previa al compartir: la imagen de la pelea en la que está el equipo
        tema = ('titulo' if t['title'] >= 0.01 else 'champions' if 0.01 <= t['top4'] < 0.99 else
                'descenso' if t['releg'] >= 0.01 else 'titulo')
        img = f"{site_url.rstrip('/')}/share/{tema}.png" if site_url and os.path.exists(os.path.join(site_dir, 'share', f'{tema}.png')) else ''
        share = f"{name}: {headline(t, best)}, según 100.000 temporadas simuladas de LaLiga."
        open(os.path.join(out, f'{slug(name)}.html'), 'w', encoding='utf-8').write(page(title, desc, body, canon, img, share))
    lst = ''.join(f"<tr><td>{i + 1}.º</td><td><a href=\"{slug(t['name'])}.html\">{e(t['name'])}</a></td><td class=\"n\">{pct(t['title'])}</td><td class=\"n\">{pct(t['top4'])}</td><td class=\"n\">{pct(t['releg'])}</td></tr>"
                  for i, t in enumerate(T))
    body = f"""<p style="color:var(--mut);margin:0">LaLiga {e(season)} · actualizado el {e(up)}</p><h1>Probabilidades de cada equipo de LaLiga</h1>
<p>Campeón, Champions y descenso según 100.000 temporadas simuladas. Pulsa en un equipo para ver su página.</p>
<div class="tw"><table><tr><th></th><th>Equipo</th><th class="n">Campeón</th><th class="n">Top 4</th><th class="n">Descenso</th></tr>{lst}</table></div>
<a class="cta" href="../">Ver la Liga en directo</a>"""
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(
        page('Probabilidades de LaLiga por equipo: campeón, Champions y descenso | Simuliga',
             f'Probabilidad de cada equipo de LaLiga de ser campeón, entrar en Champions o descender, según 100.000 temporadas simuladas. Actualizado el {up}.',
             body, f"{site_url.rstrip('/')}/equipo/" if site_url else ''))
    return [slug(t['name']) for t in T]


def privacidad(site_dir, site_url=''):
    """Política de privacidad -> site/privacidad/index.html. El nombre del responsable sale de la
    variable RESPONSABLE (variable del repositorio); el contacto, de CONTACTO."""
    e = html.escape
    quien = (os.environ.get('RESPONSABLE') or '').strip() or 'El editor de Simuliga'
    mail = (os.environ.get('CONTACTO') or 'hola@simuliga.es').strip()
    m = f'<a href="mailto:{e(mail)}">{e(mail)}</a>'
    body = f"""<h1>Privacidad</h1>
<p style="color:var(--mut)">Última actualización: 23 de diciembre de 2026</p>
<p>En resumen: para usar Simuliga no tienes que darnos ningún dato y la web no usa cookies. Solo guardamos tu correo si te apuntas a la newsletter, y lo borras cuando quieras.</p>
<h2>Quién se ocupa de tus datos</h2>
<p>{e(quien)}, responsable de simuliga.es. Para cualquier cosa sobre tus datos, escribe a {m}.</p>
<h2>Cuando visitas la web</h2>
<ul>
<li><b>Sin cookies.</b> Si eliges «Tu equipo», el navegador lo recuerda en tu propio dispositivo (almacenamiento local) para enseñártelo la próxima vez. Si juegas una temporada desde cero, tus resultados se guardan igual, en tu dispositivo. Nada de eso nos llega; puedes borrarlo desde los ajustes del navegador.</li>
<li><b>Contador de visitas.</b> Usamos Cloudflare Web Analytics para saber cuántas personas leen cada página, desde qué país y de qué web vienen. No guarda nada en tu dispositivo y Cloudflare dice no usarlo para identificar ni seguir a nadie de una web a otra.</li>
<li><b>Alojamiento.</b> La web está en GitHub Pages, que puede registrar la dirección IP de las visitas por seguridad.</li>
</ul>
<h2>Si te apuntas a la newsletter</h2>
<p>Guardamos tu correo para mandarte el resumen de LaLiga de cada martes. Lo hacemos porque tú lo pides (tu consentimiento, art. 6.1.a del RGPD) y lo conservamos hasta que te des de baja. Te pedimos que confirmes la suscripción desde tu correo y cada envío lleva un enlace para darte de baja.</p>
<p>Los correos los envía Brevo, una empresa francesa que trata los datos por encargo nuestro y los guarda en la Unión Europea. Brevo registra si se abre el correo y qué enlaces se pulsan; solo miramos esas cifras en conjunto.</p>
<h2>Con quién se comparten</h2>
<p>Solo con los proveedores que acabamos de nombrar, para lo que se ha dicho. Cloudflare y GitHub son empresas de EE. UU. adheridas al Marco de Privacidad de Datos UE-EE. UU. No vendemos tus datos ni los cedemos para publicidad. Si sigues a Simuliga en Telegram, Bluesky o X, se aplica la política de privacidad de esas redes.</p>
<h2>Tus derechos</h2>
<p>Puedes pedir ver, corregir o borrar tus datos, oponerte a que los usemos, limitar su uso o llevártelos, y retirar tu consentimiento cuando quieras. Escribe a {m}. Si crees que no los hemos tratado bien, puedes reclamar ante la Agencia Española de Protección de Datos (<a href="https://www.aepd.es" rel="noopener">aepd.es</a>).</p>
<a class="cta" href="../">Volver a la Liga en directo</a>"""
    out = os.path.join(site_dir, 'privacidad'); os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(
        page('Privacidad | Simuliga', 'Qué datos trata Simuliga: ninguno para visitar la web, sin cookies; tu correo solo si te apuntas a la newsletter.',
             body, f"{site_url.rstrip('/')}/privacidad/" if site_url else ''))


if __name__ == '__main__':
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = json.load(open(os.path.join(root, 'site', 'data.json')))
    print(generate(d, os.path.join(root, 'site'), os.environ.get('SITE_URL', '')))
