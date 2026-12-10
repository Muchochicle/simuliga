"""Páginas para las tres preguntas que más se buscan -> site/<tema>/index.html

  quien-gana-la-liga/      ¿Quién gana la Liga?          (probabilidad de ser campeón)
  quien-va-a-la-champions/ ¿Quién entra en Champions?    (top 4, y top 5 por si hay plaza extra)
  quien-baja-a-segunda/    ¿Quién baja a Segunda?        (descenso)

Cada página responde en la primera línea con la cifra del día, tiene la tabla de todos los equipos
con opciones, un gráfico de cómo ha cambiado durante la temporada (SVG, sin JavaScript), los
partidos de la jornada que más pueden moverlo y unas preguntas frecuentes. Lo llama build.py.
"""
from __future__ import annotations
import datetime as dt, html, json, os, sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pages import page, slug, pct, fecha, MESES, FEM  # noqa: E402

MAD = ZoneInfo('Europe/Madrid')
DIAS = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom']
MES3 = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

TEMAS = {
    'title': dict(dir='quien-gana-la-liga', share='titulo', col='Campeón', menu='¿Quién gana la Liga?',
                  que='ganar la Liga', que_n='el título'),
    'top4': dict(dir='quien-va-a-la-champions', share='champions', col='Top 4', menu='¿Quién va a la Champions?',
                 que='entrar en Champions', que_n='la Champions'),
    'releg': dict(dir='quien-baja-a-segunda', share='descenso', col='Desciende', menu='¿Quién baja a Segunda?',
                  que='descender', que_n='el descenso'),
}

# Colores de las líneas (paleta categórica validada para daltonismo, en claro y en oscuro)
SERIES = ['light-dark(#257de0,#338ced)', 'light-dark(#f47230,#e76624)', 'light-dark(#00b894,#00a888)']

EXTRA_CSS = """.ans{font-size:20px;margin:10px 0 0}
.chart{margin:8px 0 4px}.chart svg{width:100%;height:auto;display:block;overflow:visible}.chart .cn{display:none}
@media(max-width:520px){.chart .cw{display:none}.chart .cn{display:block}.bw{display:none}}
td.tm{white-space:nowrap}
.chart .g{stroke:var(--rule);stroke-width:1}.chart .ax{fill:var(--mut);font-size:12px}
.chart .lb{fill:var(--ink);font-size:13px;font-weight:600}.chart .ln{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.chart .hit{fill:transparent}.chart .hit:hover{fill:var(--ink);fill-opacity:.12}
.lg{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:14px;color:var(--mut);margin:6px 0 0}
.lg i{display:inline-block;width:14px;height:3px;border-radius:2px;vertical-align:middle;margin-right:6px}
.up{color:var(--heat)}.dn{color:var(--mut)}
details{margin-top:10px;font-size:15px}summary{cursor:pointer;color:var(--mut)}
.faq h3{font-size:18px;margin:18px 0 4px}.faq p{margin:0}
.tm a{font-weight:600}
.mas{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.mas a{border:1px solid var(--rule);border-radius:999px;padding:6px 12px;text-decoration:none;color:var(--ink)}"""


def art(t, cap=False):
    a = ('la ' if t['id'] in FEM else 'el ') + t['name']
    return a[0].upper() + a[1:] if cap else a


def de(t):
    return ('de la ' if t['id'] in FEM else 'del ') + t['name']


def lista(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' y ' + xs[-1]


def num(x, d=1):
    return f'{x:.{d}f}'.replace('.', ',')


def corto(p):
    """Porcentaje para tablas y frases cortas: 92,6 % · >99,9 % · <0,1 %."""
    if p <= 0:
        return '0 %'
    if p < 0.001:
        return '<0,1 %'
    if 0.999 < p < 1:
        return '>99,9 %'
    return f'{num(100 * p)} %'


def cuando(utc):
    t = dt.datetime.fromisoformat(utc.replace('Z', '+00:00')).astimezone(MAD)
    return f"{DIAS[t.weekday()]} {t.day} {MES3[t.month - 1]}, {t:%H:%M}"


def evolucion(data):
    """Serie temporal (fecha, {equipo: prob}) por métrica; añade la cifra de hoy si falta."""
    ev = [x for x in data.get('evolution') or [] if x.get('date')]
    hoy = {'date': data['updated'], **{m: {t['id']: t[m] for t in data['teams']} for m in TEMAS}}
    if not ev or ev[-1]['date'] != data['updated']:
        ev = ev + [hoy]
    else:
        ev = ev[:-1] + [hoy]  # la última foto, con las cifras exactas de la tabla
    return ev


def hace_una_semana(ev, metric, updated):
    lim = dt.date.fromisoformat(updated) - dt.timedelta(days=7)
    prev = [x for x in ev if dt.date.fromisoformat(x['date']) <= lim]
    return (prev[-1]['date'], prev[-1][metric]) if prev else (None, None)


def grafico(ev, metric, equipos, names, W=640, R=150, cls='cw'):
    """Líneas de la probabilidad de los equipos elegidos a lo largo de la temporada."""
    H, L, T, B = 250, 40, 12, 26
    d0 = dt.date.fromisoformat(ev[0]['date']); d1 = dt.date.fromisoformat(ev[-1]['date'])
    span = max(1, (d1 - d0).days)
    X = lambda d: L + (W - L - R) * (dt.date.fromisoformat(d) - d0).days / span
    Y = lambda p: T + (H - T - B) * (1 - p)
    out = [f'<svg class="{cls}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="gt">']
    for p in (0, .25, .5, .75, 1):
        out.append(f'<line class="g" x1="{L}" x2="{W - R}" y1="{Y(p):.1f}" y2="{Y(p):.1f}"/>'
                   f'<text class="ax" x="{L - 6}" y="{Y(p) + 4:.1f}" text-anchor="end">{round(100 * p)} %</text>')
    # meses en el eje horizontal
    m = dt.date(d0.year, d0.month, 1)
    while m <= d1:
        if m >= d0:
            x = L + (W - L - R) * (m - d0).days / span
            out.append(f'<text class="ax" x="{x:.1f}" y="{H - 6}" text-anchor="middle">{MES3[m.month - 1]}</text>')
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    ends = []
    for k, tid in enumerate(equipos):
        pts = [(X(x['date']), Y(x[metric].get(tid, 0)), x['date'], x[metric].get(tid, 0)) for x in ev]
        path = ' '.join(f'{"M" if i == 0 else "L"}{px:.1f},{py:.1f}' for i, (px, py, _, _) in enumerate(pts))
        out.append(f'<path class="ln" d="{path}" style="stroke:{SERIES[k]}"/>')
        for px, py, d, v in pts:  # zonas de lectura al pasar el ratón (más grandes que el punto)
            y, mo, dd = map(int, d.split('-'))
            out.append(f'<circle class="hit" cx="{px:.1f}" cy="{py:.1f}" r="7"><title>{html.escape(names[tid])}: {corto(v)} el {dd} {MES3[mo - 1]}</title></circle>')
        ends.append([pts[-1][1], pts[-1][0], pts[-1][3], tid, k])
    # etiquetas al final de cada línea, separadas para que no se pisen
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 16)
    over = ends[-1][0] - (H - B) if ends else 0
    if over > 0:
        for x in ends:
            x[0] -= over
    for ly, ex, v, tid, k in ends:
        out.append(f'<circle cx="{ex:.1f}" cy="{Y(v):.1f}" r="4" style="fill:{SERIES[k]};stroke:var(--bg);stroke-width:2"/>'
                   f'<text class="lb" x="{ex + 10:.1f}" y="{ly + 4:.1f}">{html.escape(names[tid])} {corto(v)}</text>')
    out.append('</svg>')
    leyenda = ''.join(f'<span><i style="background:{SERIES[k]}"></i>{html.escape(names[tid])}</span>' for k, tid in enumerate(equipos))
    return ''.join(out), leyenda


def generate(data, site_dir, site_url=''):
    T = data['teams']; N = data['names']; season = data.get('season', ''); up = fecha(data['updated'])
    by = {t['id']: t for t in T}; e = html.escape
    pos = {t['id']: i + 1 for i, t in enumerate(T)}
    ev = evolucion(data)
    base = site_url.rstrip('/') + '/' if site_url else ''
    fx = {(f['h'], f['a']): f for f in data.get('fixtures') or []}
    played, left = data.get('matches_played', 0), data.get('matches_left', 0)
    hechos = []
    for metric, cfg in TEMAS.items():
        ranked = sorted(T, key=lambda t: -t[metric])
        con = [t for t in ranked if t[metric] >= 0.001] or ranked[:3]
        if metric == 'releg':
            con = con[:max(6, sum(1 for t in con if t[metric] >= 0.01))]
        a, b, c = ranked[0], ranked[1], ranked[2]
        wk_date, wk = hace_una_semana(ev, metric, data['updated'])

        if metric == 'title':
            h1 = f'¿Quién gana la Liga {season}?'
            ans = (f'{art(a, True)} gana la Liga en el {pct(a[metric])} de 100.000 temporadas simuladas. '
                   f'{art(b, True)}, en el {pct(b[metric])}; {art(c)}, en el {pct(c[metric])}.')
            desc = f"{a['name']} campeón en el {corto(a[metric])} de 100.000 temporadas simuladas; {b['name']} {corto(b[metric])}, {c['name']} {corto(c[metric])}. Actualizado tras cada partido ({up})."
            title = f'¿Quién gana la Liga {season}? Probabilidades de cada equipo | Simuliga'
        elif metric == 'top4':
            h1 = f'¿Quién va a la Champions? LaLiga {season}'
            seguros = [t for t in ranked if t[metric] >= 0.99]
            pelea = [t for t in ranked if 0.01 <= t[metric] < 0.99][:5]
            ans = ('Entran los cuatro primeros. ' +
                   (f"{lista(art(t, i == 0) for i, t in enumerate(seguros))} {'lo tiene' if len(seguros) == 1 else 'lo tienen'} casi hecho. " if seguros else '') +
                   ('Por el resto pelean ' + lista(f"{art(t)} ({corto(t[metric])})" for t in pelea) + '.' if pelea else ''))
            desc = 'Probabilidad de entrar en Champions de cada equipo de LaLiga: ' + ', '.join(f"{t['name']} {corto(t[metric])}" for t in ranked[:6]) + f'. 100.000 temporadas simuladas, actualizado el {up}.'
            title = f'¿Quién va a la Champions? Probabilidades de LaLiga {season} | Simuliga'
        else:
            h1 = f'¿Quién baja a Segunda? Descenso en LaLiga {season}'
            ans = ('Bajan tres. Hoy los más probables son ' +
                   lista(f"{art(t)} ({corto(t[metric])})" for t in ranked[:3]) +
                   (f"; después, {art(ranked[3])} ({corto(ranked[3][metric])})" if ranked[3][metric] >= 0.01 else '') + '.')
            desc = 'Probabilidad de descenso de cada equipo de LaLiga: ' + ', '.join(f"{t['name']} {corto(t[metric])}" for t in ranked[:6]) + f'. 100.000 temporadas simuladas, actualizado el {up}.'
            title = f'¿Quién baja a Segunda? Probabilidades de descenso LaLiga {season} | Simuliga'

        # tabla
        extra_th = '<th class="n">Con 5.ª plaza</th>' if metric == 'top4' else ''
        filas = []
        for t in con:
            cambio = ''
            if wk is not None:
                dlt = 100 * (t[metric] - wk.get(t['id'], 0))
                if abs(dlt) >= 0.05:
                    cambio = f'<span class="{"up" if dlt > 0 else "dn"}">{"+" if dlt > 0 else "−"}{num(abs(dlt))}</span>'
                else:
                    cambio = '<span class="dn">=</span>'
            w = max(1, round(100 * t[metric]))
            filas.append(f'<tr><td>{pos[t["id"]]}.º</td><td class="tm"><a href="../equipo/{slug(t["name"])}.html">{e(t["name"])}</a></td>'
                         f'<td class="n">{t["pts"]}</td><td class="n">{num(t["xpts"])}</td>'
                         f'<td class="n"><strong>{corto(t[metric])}</strong></td>'
                         + (f'<td class="n">{corto(t["top5"])}</td>' if metric == 'top4' else '') +
                         f'<td class="bw"><span class="bar" style="width:{w}%"></span></td>'
                         + (f'<td class="n">{cambio}</td>' if wk is not None else '') + '</tr>')
        wk_th = f'<th class="n">En 7 días</th>' if wk is not None else ''
        tabla = (f'<div class="tw"><table><tr><th></th><th>Equipo</th><th class="n">Puntos</th><th class="n">Previstos</th>'
                 f'<th class="n">{cfg["col"]}</th>{extra_th}<th></th>{wk_th}</tr>{"".join(filas)}</table></div>'
                 f'<p style="color:var(--mut);font-size:14px">Puntos previstos: media al final de la temporada en las simulaciones.'
                 + (f' En 7 días: cambio en puntos porcentuales desde el {fecha(wk_date)}.' if wk is not None else '')
                 + (' Con 5.ª plaza: si LaLiga consigue una plaza extra de Champions por el rendimiento de sus clubes en Europa.' if metric == 'top4' else '')
                 + (f' Solo equipos con al menos un 0,1 %.' if len(con) < len(T) else '') + '</p>')

        # gráfico de la temporada
        # en el gráfico, los equipos con la pelea más abierta (sin los que ya lo tienen hecho)
        abiertos = [t['id'] for t in ranked if 0.01 <= t[metric] <= 0.99][:3]
        elegidos = abiertos + [t['id'] for t in ranked if t['id'] not in abiertos][:max(0, 2 - len(abiertos))]
        svg, leyenda = grafico(ev, metric, elegidos, N)
        svg += grafico(ev, metric, elegidos, N, W=380, R=138, cls='cn')[0]  # versión para móvil, con letra legible
        datos = ''.join(f"<tr><td>{fecha(x['date'])}</td>" + ''.join(f'<td class="n">{corto(x[metric].get(tid, 0))}</td>' for tid in elegidos) + '</tr>' for x in ev)
        chart = (f'<h2 id="gt">Cómo ha cambiado esta temporada</h2><div class="lg">{leyenda}</div><div class="chart">{svg}</div>'
                 f'<p style="color:var(--mut);font-size:14px;margin:0">Probabilidad de {cfg["que"]} de los equipos con la pelea más abierta hoy, recalculada cada semana solo con lo que se sabía entonces.</p>'
                 f'<details><summary>Ver los datos del gráfico</summary><div class="tw"><table><tr><th>Fecha</th>'
                 + ''.join(f'<th class="n">{e(N[tid])}</th>' for tid in elegidos) + f'</tr>{datos}</table></div></details>')

        # partidos de la jornada que más lo mueven
        clave = []
        for s in data.get('stakes') or []:
            for k in s.get('all') or s.get('key') or []:
                if k['metric'] == metric and k.get('swing', 0) >= 0.02:
                    clave.append((k['swing'], s['h'], s['a'], k))
        clave.sort(key=lambda x: -x[0])
        vistos, items = set(), []
        for sw, h, a_, k in clave:
            if (h, a_) in vistos:
                continue
            vistos.add((h, a_))
            f = fx.get((h, a_), {}); t = by[k['team']]
            nombre = f"{e(N[h])} – {e(N[a_])}"
            fn = f"{slug(N[h])}-{slug(N[a_])}.html"
            if os.path.exists(os.path.join(site_dir, 'partido', fn)):
                nombre = f'<a href="../partido/{fn}">{nombre}</a>'
            cuando_txt = f" ({cuando(f['utc'])})" if f.get('utc') else ''
            v = k['v']
            hh, aa = by[h], by[a_]
            items.append(f"<li><b>{nombre}</b>{cuando_txt}: {e(cfg['que_n'])} {e(de(t))} va del {corto(min(v))} al {corto(max(v))}. "
                         f"Si gana {e(art(hh))}, {corto(v[0])}; si empatan, {corto(v[1])}; si gana {e(art(aa))}, {corto(v[2])}.</li>")
            if len(items) == 4:
                break
        jornada = (f'<h2>Los partidos que más pueden cambiarlo</h2><ul>{"".join(items)}</ul>' if items else '')

        # preguntas frecuentes
        lead = ranked[0]
        faq = [('¿Cómo se calculan estas probabilidades?',
                f'Un modelo estadístico (Dixon-Coles) estima la fuerza de ataque y de defensa de cada equipo con los goles y los goles esperados (xG) '
                f'de sus partidos de Liga desde 2019, dando más peso a lo reciente. Con esas fuerzas jugamos los {left} partidos que faltan 100.000 veces, '
                f'con los desempates del reglamento, y contamos en cuántas temporadas pasa cada cosa.'),
               ('¿Cada cuánto se actualizan?',
                'Después de cada partido. Mientras se juega, la portada muestra el marcador y cómo quedaría la Liga con cada resultado; '
                'al terminar, el modelo se reajusta y vuelve a simular toda la temporada.'),
               ('¿Son fiables?',
                'Las hemos puesto a prueba con las tres temporadas anteriores, prediciendo cada jornada sin mirar el futuro: lo que el modelo da como probable '
                'pasa más o menos con esa frecuencia. No conoce lesiones ni alineaciones, así que las casas de apuestas afinan algo más.')]
        if metric == 'title':
            faq.insert(0, (f'¿Con cuántos puntos acabaría {art(lead)}?',
                           f"Con unos {num(lead['xpts'])} puntos de media: entre {lead['p10']} y {lead['p90']} en el 80 % de las simulaciones. Ahora tiene {lead['pts']} en {lead['pj']} partidos."))
        elif metric == 'top4':
            faq.insert(0, ('¿Cuántas plazas de Champions tiene LaLiga?',
                           'Cuatro directas, para los cuatro primeros. Algunas temporadas la UEFA da una plaza extra a los dos países cuyos clubes rinden mejor en Europa; '
                           'si LaLiga la consigue, entra también el quinto. Por eso la tabla muestra las dos cifras.'))
        else:
            dec7 = sorted(T, key=lambda t: -t['xpts'])[16]
            faq.insert(0, ('¿Cuántos equipos bajan a Segunda?',
                           'Tres: los que acaban 18.º, 19.º y 20.º. Si hay empate a puntos decide primero el enfrentamiento directo, y así lo aplican también las simulaciones.'))
            faq.insert(1, ('¿Con cuántos puntos se salva un equipo?',
                           f"Como referencia: el equipo que hoy proyectamos 17.º, {art(dec7)}, acaba de media con unos {num(dec7['xpts'])} puntos."))
        faq_html = '<div class="faq"><h2>Preguntas frecuentes</h2>' + ''.join(f'<h3>{e(q)}</h3><p>{e(r)}</p>' for q, r in faq) + '</div>'
        ld = {'@context': 'https://schema.org', '@type': 'FAQPage',
              'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': r}} for q, r in faq]}

        otros = ''.join(f'<a href="../{TEMAS[m]["dir"]}/">{e(TEMAS[m]["menu"])}</a>' for m in TEMAS if m != metric)
        body = (f'<p style="color:var(--mut);margin:0">LaLiga {e(season)} · actualizado el {e(up)} · {played} partidos jugados, {left} por jugar</p>'
                f'<h1>{e(h1)}</h1><p class="ans">{e(ans)}</p>'
                f'<h2>Probabilidad de cada equipo</h2>{tabla}{chart}{jornada}'
                f'<a class="cta" href="../index.html">Ver la Liga en directo y el simulador «¿Y si…?»</a>'
                f'{faq_html}<h2>Más preguntas</h2><div class="mas">{otros}<a href="../equipo/index.html">Todos los equipos</a><a href="../partido/index.html">Pronósticos de la jornada</a></div>'
                f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>')
        canon = f"{base}{cfg['dir']}/" if base else ''
        doc = page(title, desc, f'<style>{EXTRA_CSS}</style>' + body, canon)
        if base:  # vista previa al compartir: la imagen del tema que se genera con cada actualización
            img = f"{base}share/{cfg['share']}.png"
            if os.path.exists(os.path.join(site_dir, 'share', f"{cfg['share']}.png")):
                doc = doc.replace('</head>', f'<meta property="og:image" content="{img}"><meta name="twitter:card" content="summary_large_image">\n</head>', 1)
        out = os.path.join(site_dir, cfg['dir']); os.makedirs(out, exist_ok=True)
        open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(doc)
        hechos.append(cfg['dir'])
    return hechos


if __name__ == '__main__':
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = json.load(open(os.path.join(root, 'site', 'data.json')))
    print(generate(d, os.path.join(root, 'site'), os.environ.get('SITE_URL', '')))
