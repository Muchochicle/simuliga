"""SEO: escribe robots.txt y sitemap.xml y pone direcciones absolutas en la vista previa (og:image/og:url).
Uso: SITE_URL=https://tu-dominio.es/ python pipeline/seo.py   (en GitHub Actions se rellena solo)"""
import datetime as dt, hashlib, html, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.environ.get('SITE_DIR') or os.path.join(ROOT, 'site')  # SITE_DIR: solo para las pruebas
url = (os.environ.get('SITE_URL') or '').strip()
if not url:
    sys.exit('Sin SITE_URL: no cambio nada.')
url = url.rstrip('/') + '/'
now = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
open(os.path.join(SITE, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\nSitemap: {url}sitemap.xml\n')
eq = os.path.join(SITE, 'equipo')
extra = []
for d in ('partido', 'equipo'):  # páginas estáticas de partidos y equipos
    p = os.path.join(SITE, d)
    if os.path.isdir(p):
        extra += [f'{d}/'] + [f'{d}/{f}' for f in sorted(os.listdir(p)) if f.endswith('.html') and f != 'index.html']
for d in ('quien-gana-la-liga', 'quien-va-a-la-champions', 'quien-baja-a-segunda', 'privacidad'):  # páginas de preguntas
    if os.path.exists(os.path.join(SITE, d, 'index.html')):
        extra.append(f'{d}/')
fijas = {'tu-temporada/': ('index.html', 'calculo.js')}  # páginas hechas a mano: su temporada también sale de data.json
fijas = {d: f for d, f in fijas.items() if os.path.exists(os.path.join(SITE, d, 'index.html'))}

p = os.path.join(SITE, 'index.html'); s = open(p, encoding='utf-8').read()
s = re.sub(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{url}share/titulo.png">', s)
s = re.sub(r'\n?<meta property="og:url" content="[^"]*">', '', s)
s = s.replace('<meta property="og:type" content="website">', f'<meta property="og:type" content="website">\n<meta property="og:url" content="{url}">')
s = re.sub(r'\n?<link rel="canonical" href="[^"]*">', '', s)
s = s.replace('<meta name="theme-color"', f'<link rel="canonical" href="{url}">\n<meta name="theme-color"', 1)
# La temporada del título y del titular de la portada («Simulador de LaLiga 2026-27…») sale de data.json, para que no se quede vieja.
try:
    temp = json.load(open(os.path.join(SITE, 'data.json'), encoding='utf-8'))['season']
    s = re.sub(r'(<(?:title|h1 id="h1")>[^<]*?LaLiga )\d{4}-\d{2}', lambda m: m.group(1) + temp, s)
    for d in fijas:
        f = os.path.join(SITE, d, 'index.html'); h0 = open(f, encoding='utf-8').read()
        h = re.sub(r'(<title>[^<]*?LaLiga )\d{4}-\d{2}', lambda m: m.group(1) + temp, h0)
        if h != h0:
            open(f, 'w', encoding='utf-8').write(h)
except (OSError, ValueError, KeyError, TypeError):
    pass
# Cifras del día en el propio HTML de la portada. La página las dibuja con JavaScript al abrirse, pero ChatGPT y otras IA
# leen el HTML sin ejecutarlo y se encontraban la tabla vacía. El JavaScript lo sustituye todo nada más cargar data.json.
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from pages import fecha, FEM
    D = json.load(open(os.path.join(SITE, 'data.json'), encoding='utf-8'))

    def num(x, d=1):
        return f'{x:.{d}f}'.replace('.', ',')

    def corto(x):
        return '0 %' if x <= 0 else '&lt;0,1 %' if x < 0.001 else '&gt;99,9 %' if 0.999 < x < 1 else num(100 * x) + ' %'

    def fila(i, t):
        k = max(range(len(t['pos'])), key=t['pos'].__getitem__)
        celdas = [t['pj'], t['pts'], corto(t['title']), corto(t['top4']), corto(t['releg']),
                  f'{num(t["xpts"])} <span class="rng">({t["p10"]}–{t["p90"]})</span>', num(t['xgf'], 2), num(t['xga'], 2)]
        return (f'<tr><td class="l num">{i}</td><td class="l tm tmc">{html.escape(t["name"])}</td>'
                + ''.join(f'<td class="num">{c}</td>' for c in celdas)
                + f'<td class="l">Más probable: {k + 1}.º ({corto(t["pos"][k])})</td></tr>')

    lider = max(D['teams'], key=lambda t: t['title'])
    nombre = {'BAR': 'Barça', 'RMA': 'Madrid'}.get(lider['id'], lider['name'])  # como en la portada
    lead = f'{"La" if lider["id"] in FEM else "El"} {html.escape(nombre)} gana la Liga en {int(100 * lider["title"] + .5)} de cada 100 temporadas simuladas'
    meta = (f'Datos oficiales del {fecha(D["updated"])} · {D["matches_played"]} partidos jugados, {D["matches_left"]} por jugar · '
            + f'{D["n_sims"]:,}'.replace(',', '.') + ' simulaciones')
    filas = ''.join(fila(i, t) for i, t in enumerate(D['teams'], 1))
except (OSError, ValueError, KeyError, TypeError, AttributeError):
    pass  # sin datos se queda como estaba
else:
    s = re.sub(r'(<p class="lead" id="lead">)[^<]*', lambda m: m.group(1) + lead, s)
    s = re.sub(r'(<p class="meta" id="meta">)[^<]*', lambda m: m.group(1) + meta, s)
    s = re.sub(r'(<tbody id="tb">).*?(</tbody>)', lambda m: m.group(1) + filas + m.group(2), s, flags=re.S)
# Enlaces a la página de cada equipo en el pie de la portada, que es la página que más visita Google. Sin ellos,
# las de equipo solo se encontraban desde /equipo/ y se quedaban en «Descubierta: actualmente sin indexar».
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from pages import slug
    N = json.load(open(os.path.join(SITE, 'data.json'), encoding='utf-8'))['names']
    eqs = sorted((slug(n), n) for n in N.values())
except (OSError, ValueError, KeyError, AttributeError):
    eqs = []
eqs = '&nbsp;· '.join(f'<a href="equipo/{sl}.html">{html.escape(n).replace(" ", "&nbsp;")}</a>'  # sin partir «Real Madrid» ni empezar línea con «·»
                      for sl, n in eqs if os.path.exists(os.path.join(SITE, 'equipo', sl + '.html')))
s = re.sub(r'<!--equipos-->.*?<!--/equipos-->', lambda m: '<!--equipos-->' + (f'<nav class="fnav" aria-label="Equipos">Equipos: {eqs}</nav>' if eqs else '') + '<!--/equipos-->', s, flags=re.S)
open(p, 'w', encoding='utf-8').write(s)
# Contador de visitas (Cloudflare Web Analytics: sin cookies) y caja de la newsletter, en todas las páginas.
# Se activan con las variables del repositorio CF_BEACON (el código público del contador) y NEWSLETTER_URL
# (la página de alta); sin ellas no se añade nada.
beacon = (os.environ.get('CF_BEACON') or '').strip()
nl = (os.environ.get('NEWSLETTER_URL') or '').strip()
TAG = ('<!--visitas--><script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
       f"data-cf-beacon='{{\"token\": \"{beacon}\"}}'></script>") if re.fullmatch(r'[0-9a-f]{20,64}', beacon) else ''
BOX = (f'<p class="nlbox" style="margin-top:12px;padding:12px 14px;background:light-dark(#EEF2F8,#17244A);border-radius:12px;font-size:15px">'
       f'<a href="{nl}" rel="noopener" style="font-weight:600">El resumen de LaLiga, cada martes por correo</a>: '
       'cómo queda todo tras la jornada, lo que más ha cambiado y lo que viene. Gratis y te das de baja cuando quieras. '
       f'<a href="{url}privacidad/" style="font-size:13px">Privacidad</a></p>') if nl.startswith('https://') else ''
n = 0
for root, _, files in os.walk(SITE):
    for f in files:
        if not f.endswith('.html'):
            continue
        fp = os.path.join(root, f); h = open(fp, encoding='utf-8').read(); h0 = h
        h = re.sub(r'<!--visitas--><script[^>]*></script>', '', h)
        h = re.sub(r'<!--newsletter--><p class="nlbox".*?</p>', '<!--newsletter-->', h, flags=re.S)
        if TAG and '</body>' in h and not f.startswith('google'):
            h = h.replace('</body>', TAG + '</body>', 1)
        if BOX:
            h = h.replace('<!--newsletter-->', '<!--newsletter-->' + BOX)
        if h != h0:
            open(fp, 'w', encoding='utf-8').write(h); n += 1


def huella(*rutas):
    """Huella del contenido de una página, sin el contador ni la caja de la newsletter (los pone este mismo script)."""
    h = hashlib.sha256()
    for r in rutas:
        t = open(r, encoding='utf-8').read() if os.path.exists(r) else ''
        t = re.sub(r'<!--visitas--><script[^>]*></script>', '', t)
        t = re.sub(r'<!--newsletter--><p class="nlbox".*?</p>', '<!--newsletter-->', t, flags=re.S)
        h.update(t.encode('utf-8'))
    return h.hexdigest()[:16]


# <lastmod> de verdad: la fecha solo cambia cuando cambia la página (huella guardada en lastmod.json, que se sube
# con los datos). Antes todas decían «hoy» en cada ejecución y Google deja de fiarse de un sitemap así.
# La portada se dibuja con data.json, así que su huella incluye los datos.
paginas = {'': huella(os.path.join(SITE, 'index.html'), os.path.join(SITE, 'data.json'))}
paginas.update({d: huella(*(os.path.join(SITE, d, x) for x in f), os.path.join(SITE, 'temporada.json')) for d, f in fijas.items()})
paginas.update({u: huella(os.path.join(SITE, u, 'index.html') if u.endswith('/') else os.path.join(SITE, u)) for u in extra})
fp = os.path.join(SITE, 'lastmod.json')
try:
    prev = json.load(open(fp, encoding='utf-8'))
except (OSError, ValueError):
    prev = {}
lastmod = {u: prev[u] if isinstance(prev.get(u), dict) and prev[u].get('h') == h else {'h': h, 't': now} for u, h in paginas.items()}
if lastmod != prev:
    with open(fp, 'w', encoding='utf-8') as f:
        json.dump(lastmod, f, ensure_ascii=False, indent=0, sort_keys=True)
        f.write('\n')
open(os.path.join(SITE, 'sitemap.xml'), 'w').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join(f'  <url><loc>{url}{u}</loc><lastmod>{lastmod[u]["t"]}</lastmod></url>\n' for u in paginas)
    + '</urlset>\n')
if TAG or BOX:
    print(f'Contador de visitas: {"sí" if TAG else "no"} · newsletter: {"sí" if BOX else "no"} · {n} páginas')
print('SEO listo para', url)
