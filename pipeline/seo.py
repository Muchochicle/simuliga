"""SEO: escribe robots.txt y sitemap.xml y pone direcciones absolutas en la vista previa (og:image/og:url).
Uso: SITE_URL=https://tu-dominio.es/ python pipeline/seo.py   (en GitHub Actions se rellena solo)"""
import datetime as dt, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
url = (os.environ.get('SITE_URL') or '').strip()
if not url:
    sys.exit('Sin SITE_URL: no cambio nada.')
url = url.rstrip('/') + '/'
today = dt.date.today().isoformat()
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
open(os.path.join(SITE, 'sitemap.xml'), 'w').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f'  <url><loc>{url}</loc><lastmod>{today}</lastmod><changefreq>hourly</changefreq></url>\n'
    + ''.join(f'  <url><loc>{url}{u}</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq></url>\n' for u in extra)
    + '</urlset>\n')
p = os.path.join(SITE, 'index.html'); s = open(p, encoding='utf-8').read()
s = re.sub(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{url}share/titulo.png">', s)
s = re.sub(r'\n?<meta property="og:url" content="[^"]*">', '', s)
s = s.replace('<meta property="og:type" content="website">', f'<meta property="og:type" content="website">\n<meta property="og:url" content="{url}">')
s = re.sub(r'\n?<link rel="canonical" href="[^"]*">', '', s)
s = s.replace('<meta name="theme-color"', f'<link rel="canonical" href="{url}">\n<meta name="theme-color"', 1)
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
if TAG or BOX:
    print(f'Contador de visitas: {"sí" if TAG else "no"} · newsletter: {"sí" if BOX else "no"} · {n} páginas')
print('SEO listo para', url)
