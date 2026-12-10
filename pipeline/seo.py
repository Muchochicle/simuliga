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
for d in ('quien-gana-la-liga', 'quien-va-a-la-champions', 'quien-baja-a-segunda'):  # páginas de preguntas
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
print('SEO listo para', url)
