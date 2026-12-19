"""Capturas de la web para revisar el diseño: ordenador y móvil, tema claro y oscuro.

Abre las páginas con Playwright (Chrome/Chromium), guarda las imágenes en .capturas/
y avisa de errores de la consola y de páginas que se salen de lado en el móvil.

Uso:
  python scripts/capturas.py                          # portada, servida desde site/
  python scripts/capturas.py equipo/real-madrid.html quien-gana-la-liga/
  python scripts/capturas.py --url https://muchochicle.github.io/simuliga/   # la web publicada
  python scripts/capturas.py --completa               # además, la página entera de arriba abajo
  python scripts/capturas.py --nombre antes           # prefijo, para comparar antes/después

En tu ordenador hace falta una vez:  pip install playwright  y  playwright install chromium
"""
import argparse
import functools
import http.server
import os
import re
import sys
import threading

from playwright.sync_api import sync_playwright

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(RAIZ, 'site')
SALIDA = os.path.join(RAIZ, '.capturas')
VISTAS = {'ordenador': dict(width=1440, height=900), 'movil': dict(width=390, height=844)}


def servir():
    """Sirve site/ en un puerto libre de este ordenador y devuelve la dirección."""
    class Silencioso(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Silencioso, directory=SITE))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{srv.server_address[1]}/'


def abrir_navegador(p):
    for opciones in ({}, {'channel': 'chrome'}):
        try:
            return p.chromium.launch(**opciones)
        except Exception as e:  # sin Chromium de Playwright, prueba con el Chrome instalado
            ultimo = e
    sys.exit(f'No se pudo abrir el navegador: {ultimo}\nInstala uno con: playwright install chromium')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paginas', nargs='*', default=[''], help='rutas dentro de site/ (por defecto, la portada)')
    ap.add_argument('--url', help='dirección base de una web ya publicada, en vez de servir site/')
    ap.add_argument('--completa', action='store_true', help='guarda también la página entera')
    ap.add_argument('--tema', choices=['claro', 'oscuro', 'los-dos'], default='los-dos')
    ap.add_argument('--vista', choices=['ordenador', 'movil', 'las-dos'], default='las-dos')
    ap.add_argument('--nombre', default='', help='prefijo de los archivos (p. ej. antes / despues)')
    args = ap.parse_args()

    base = args.url.rstrip('/') + '/' if args.url else servir()
    temas = {'claro': ['light'], 'oscuro': ['dark'], 'los-dos': ['light', 'dark']}[args.tema]
    vistas = list(VISTAS) if args.vista == 'las-dos' else [args.vista]
    os.makedirs(SALIDA, exist_ok=True)
    problemas = 0

    with sync_playwright() as p:
        nav = abrir_navegador(p)
        for pagina in args.paginas:
            nombre = re.sub(r'[^a-z0-9]+', '-', (pagina or 'portada').lower()).strip('-') or 'portada'
            if args.nombre:
                nombre = f'{args.nombre}-{nombre}'
            for vista in vistas:
                for tema in temas:
                    ctx = nav.new_context(viewport=VISTAS[vista], color_scheme=tema,
                                          is_mobile=vista == 'movil', has_touch=vista == 'movil', locale='es-ES')
                    if not args.url:  # en local, sin contadores ni otras webs: solo cuenta lo que es de site/
                        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
                    pg = ctx.new_page()
                    errores = []
                    pg.on('console', lambda m: errores.append(m.text) if m.type == 'error' and (
                        args.url or (m.location or {}).get('url', base).startswith(base)) else None)
                    pg.on('pageerror', lambda e: errores.append(str(e)))
                    pg.goto(base + pagina, wait_until='load', timeout=60000)
                    pg.wait_for_timeout(1500)  # deja que se pinten los datos y terminen las animaciones
                    archivo = os.path.join(SALIDA, f'{nombre}-{vista}-{"claro" if tema == "light" else "oscuro"}')
                    pg.screenshot(path=archivo + '.png')
                    if args.completa:
                        pg.screenshot(path=archivo + '-completa.png', full_page=True)
                    ancho = pg.evaluate('[document.documentElement.scrollWidth, innerWidth]')
                    aviso = []
                    if ancho[0] > ancho[1] + 1:
                        aviso.append(f'se sale de lado ({ancho[0]}px en una pantalla de {ancho[1]}px)')
                    aviso += [f'error de consola: {t[:200]}' for t in errores]
                    problemas += len(aviso)
                    print(os.path.relpath(archivo, RAIZ) + '.png', *(['  ⚠ ' + a for a in aviso] or ['  ok']), sep='\n')
                    ctx.close()
        nav.close()
    print(f'\n{problemas} aviso(s). Capturas en .capturas/')


if __name__ == '__main__':
    main()
