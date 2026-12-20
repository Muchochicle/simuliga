"""Páginas estáticas por partido para buscadores -> site/partido/<local>-<visitante>.html y site/partido/index.html

Antes del partido: probabilidades 1X2, marcadores más probables, goles esperados y lo que se juega
cada equipo en la Liga. Después: lo que decía el modelo y el resultado (sale del registro de
pronósticos), así la dirección sigue siendo útil y queda constancia de aciertos y fallos.
Lo llama build.py tras cada actualización.
"""
from __future__ import annotations
import datetime as dt, html, json, os, sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import score_matrix  # noqa: E402
from pages import CSS, page, slug, pct, fecha, MESES, FEM  # noqa: E402

MAD = ZoneInfo('Europe/Madrid')
DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
QUE = {'title': 'ganar la Liga', 'top4': 'entrar en Champions', 'releg': 'descender'}
EXTRA_CSS = """.x3{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:20px 0}
.x3 div{background:var(--soft);border-radius:12px;padding:10px 12px}.x3 b{display:block;font:800 30px/1.15 Archivo,Inter,sans-serif;font-variant-numeric:tabular-nums}.x3 span{color:var(--mut);font-size:14px}
.x3 .on{outline:2px solid var(--heat)}.fm{font-variant-numeric:tabular-nums;letter-spacing:.08em}"""


def art(i, name, cap=False):
    a = ('la ' if i in FEM else 'el ') + name
    return a[0].upper() + a[1:] if cap else a


def cuando(utc):
    t = dt.datetime.fromisoformat(utc.replace('Z', '+00:00')).astimezone(MAD)
    return f"{DIAS[t.weekday()]} {t.day} de {MESES[t.month - 1]} a las {t:%H:%M}"


def p0(v):
    return f'{round(100 * v)} %'


def page_slug(N, h, a):
    return f"{slug(N[h])}-{slug(N[a])}"


def forma(rows, team):
    """Últimos cinco resultados del equipo (V/E/D), del más antiguo al más reciente."""
    out = []
    for r in rows:
        if team in (r['h'], r['a']):
            g, c = (r['result'][0], r['result'][1]) if r['h'] == team else (r['result'][1], r['result'][0])
            out.append('V' if g > c else 'E' if g == c else 'D')
    return ' '.join(out[-5:]) or '—'


def generate(data, site_dir, site_url='', ledger_rows=None):
    out = os.path.join(site_dir, 'partido'); os.makedirs(out, exist_ok=True)
    N = data['names']; T = {t['id']: t for t in data['teams']}; e = html.escape
    pos = {t['id']: i + 1 for i, t in enumerate(data['teams'])}
    rows = ledger_rows if ledger_rows is not None else []
    done = sorted([r for r in rows if r.get('result')], key=lambda r: r['date'])
    stakes = {(s['h'], s['a']): s for s in data.get('stakes') or []}
    base = site_url.rstrip('/') + '/partido/' if site_url else ''
    img = (site_url.rstrip('/') + '/share/jornada.png') if site_url and os.path.exists(os.path.join(site_dir, 'share', 'jornada.png')) else ''
    style = f'<style>{EXTRA_CSS}</style>'
    made, upcoming, recent = [], [], []

    for f in [f for f in data['fixtures'] if f.get('when') and f.get('utc')]:
        h, a = f['h'], f['a']; s = page_slug(N, h, a); jor = f" (jornada {f['round']})" if f.get('round') else ''
        M = score_matrix(f['lam'], f['nu'], data['model']['rho'])
        top = sorted(((M[i, j], i, j) for i in range(M.shape[0]) for j in range(M.shape[1])), reverse=True)[:6]
        fav = max(range(3), key=lambda k: f['p'][k])
        title = f"{N[h]} – {N[a]}: pronóstico y probabilidades{jor} | Simuliga"
        desc = (f"{N[h]}–{N[a]}, {cuando(f['utc'])}: gana {art(h, N[h])} {p0(f['p'][0])}, empate {p0(f['p'][1])}, "
                f"gana {art(a, N[a])} {p0(f['p'][2])}. Marcador más probable si se cumple el favorito: {f.get('likely') or f'{top[0][1]}-{top[0][2]}'}. Lo que se juegan en la Liga.")
        lines = []
        for l in (stakes.get((h, a)) or {}).get('key', [])[:3]:
            lines.append(f"<tr><td>{e(N[l['team']])}: {QUE[l['metric']]}</td>" + ''.join(f'<td class="n">{pct(v)}</td>' for v in l['v']) + '</tr>')
        st_html = ('<h2>Lo que se juegan en la Liga</h2><p>Probabilidad según el resultado, con el resto de la temporada simulada:</p>'
                   f'<div class="tw"><table><tr><th></th><th class="n">Si gana {e(N[h])}</th><th class="n">Si empatan</th><th class="n">Si gana {e(N[a])}</th></tr>{"".join(lines)}</table></div>') if lines else ''
        side = lambda i: (f"<tr><td><a href=\"../equipo/{slug(N[i])}.html\">{e(N[i])}</a></td><td class=\"n\">{pos[i]}.º</td><td class=\"n\">{T[i]['pts']}</td>"
                          f"<td class=\"n fm\">{forma(done, i)}</td><td class=\"n\">{pct(T[i]['title'])}</td><td class=\"n\">{pct(T[i]['top4'])}</td><td class=\"n\">{pct(T[i]['releg'])}</td></tr>")
        body = f"""<p style="color:var(--mut);margin:0">LaLiga {e(data.get('season', ''))}{e(jor)} · {e(cuando(f['utc']))}</p>
<h1>{e(N[h])} – {e(N[a])}: pronóstico y probabilidades</h1>
<p>Según nuestro modelo de goles y goles esperados (xG), {('el favorito' + (', por poco,' if sorted(f['p'])[2] - sorted(f['p'])[1] < 0.05 else '') + ' es ' + e(art(h if fav == 0 else a, N[h if fav == 0 else a]))) if fav != 1 else 'el resultado más probable es el empate'}. Esperamos {f"{f['lam']:.1f}".replace('.', ',')} goles {e('de la ' if h in FEM else 'del ')}{e(N[h])} y {f"{f['nu']:.1f}".replace('.', ',')} {e('de la ' if a in FEM else 'del ')}{e(N[a])}.</p>
<div class="x3"><div class="{'on' if fav == 0 else ''}"><b>{p0(f['p'][0])}</b><span>Gana {e(N[h])}</span></div><div class="{'on' if fav == 1 else ''}"><b>{p0(f['p'][1])}</b><span>Empate</span></div><div class="{'on' if fav == 2 else ''}"><b>{p0(f['p'][2])}</b><span>Gana {e(N[a])}</span></div></div>
<!--compartir-->
<h2>Marcadores más probables</h2>
<div class="tw"><table>{''.join(f'<tr><td>{i}-{j}</td><td class="bw"><span class="bar" style="width:{max(2, round(100 * v / top[0][0]))}%"></span></td><td class="n">{pct(v)}</td></tr>' for v, i, j in top)}</table></div>
{st_html}
<h2>Cómo llegan</h2>
<div class="tw"><table><tr><th>Equipo</th><th class="n">Puesto</th><th class="n">Puntos</th><th class="n">Últimos 5</th><th class="n">Campeón</th><th class="n">Top 4</th><th class="n">Descenso</th></tr>{side(h)}{side(a)}</table></div>
<p style="color:var(--mut);font-size:14px">Últimos 5: V victoria, E empate, D derrota (el más reciente, a la derecha). Campeón, top 4 y descenso: probabilidades según 100.000 temporadas simuladas.</p>
<a class="cta" href="../#jornada">Seguir el partido en directo: el marcador y cómo cambia la Liga</a>"""
        share = (f"{N[h]} – {N[a]} ({cuando(f['utc'])}): gana {art(h, N[h])} {p0(f['p'][0])}, empate {p0(f['p'][1])}, "
                 f"gana {art(a, N[a])} {p0(f['p'][2])}, según el modelo de Simuliga.")
        open(os.path.join(out, s + '.html'), 'w', encoding='utf-8').write(page(title, desc, style + body, base + s + '.html' if base else '', img, share))
        made.append(s); upcoming.append((f, s))

    for r in [r for r in done if r.get('src') == 'previa']:  # partidos jugados con pronóstico guardado antes de empezar
        h, a = r['h'], r['a']; s = page_slug(N, h, a); hg, ag = r['result']
        k = 0 if hg > ag else 1 if hg == ag else 2; fav = max(range(3), key=lambda i: r['p'][i])
        lab = [f'Gana {N[h]}', 'Empate', f'Gana {N[a]}']
        low = [f'gana {art(h, N[h])}', 'empate', f'gana {art(a, N[a])}']
        verdict = ('El modelo acertó el favorito.' if fav == k else
                   f'El modelo daba el empate como lo más probable ({p0(r["p"][1])}) y no se dio.' if fav == 1 else
                   f'El favorito del modelo era {art(h if fav == 0 else a, N[h if fav == 0 else a])} ({p0(r["p"][fav])}) y no ganó.')
        title = f"{N[h]} {hg}-{ag} {N[a]}: lo que decía el modelo | Simuliga"
        desc = f"{N[h]} {hg}-{ag} {N[a]} ({fecha(r['date'])}). Antes del partido, Simuliga daba: {low[0]} {p0(r['p'][0])}, empate {p0(r['p'][1])}, {low[2]} {p0(r['p'][2])}."
        body = f"""<p style="color:var(--mut);margin:0">LaLiga {e(data.get('season', ''))} · {e(fecha(r['date']))}</p>
<h1>{e(N[h])} {hg}-{ag} {e(N[a])}: lo que decía el modelo</h1>
<p>Este pronóstico se guardó antes del partido y no se ha tocado después. {e(verdict)}</p>
<div class="x3">{''.join(f'<div class="{"on" if i == k else ""}"><b>{p0(r["p"][i])}</b><span>{e(lab[i])}{" · resultado" if i == k else ""}</span></div>' for i in range(3))}</div>
<!--compartir-->
<p><a href="../#aciertos">Ver todos los aciertos y fallos del modelo esta temporada</a></p>
<a class="cta" href="../">Ver la Liga en directo</a>"""
        share = f"{N[h]} {hg}-{ag} {N[a]}. Antes del partido, el modelo daba: {low[0]} {p0(r['p'][0])}, empate {p0(r['p'][1])}, {low[2]} {p0(r['p'][2])}. {verdict}"
        open(os.path.join(out, s + '.html'), 'w', encoding='utf-8').write(page(title, desc, style + body, base + s + '.html' if base else '', img, share))
        made.append(s); recent.append((r, s))

    up = fecha(data['updated'])
    jor = next((f['round'] for f, _ in upcoming if f.get('round')), None)
    li_up = ''.join(f"<tr><td>{e(f['when'])}</td><td><a href=\"{s}.html\">{e(N[f['h']])} – {e(N[f['a']])}</a></td>" + ''.join(f'<td class="n">{p0(v)}</td>' for v in f['p']) + '</tr>' for f, s in upcoming)
    li_re = ''.join(f"<tr><td>{e(fecha(r['date']))}</td><td><a href=\"{s}.html\">{e(N[r['h']])} {r['result'][0]}-{r['result'][1]} {e(N[r['a']])}</a></td>" + ''.join(f'<td class="n">{p0(v)}</td>' for v in r['p']) + '</tr>' for r, s in reversed(recent[-20:]))
    head = '<tr><th>Fecha</th><th>Partido</th><th class="n">1</th><th class="n">X</th><th class="n">2</th></tr>'
    body = f"""<p style="color:var(--mut);margin:0">LaLiga {e(data.get('season', ''))} · actualizado el {e(up)}</p>
<h1>Pronósticos de {'la jornada ' + str(jor) if jor else 'los próximos partidos'} de LaLiga</h1>
<p>Probabilidades de cada partido según nuestro modelo de goles y goles esperados (xG). Pulsa en un partido para ver los marcadores más probables y lo que se juega cada equipo.</p>
{f'<div class="tw"><table>{head}{li_up}</table></div>' if li_up else '<p>Aún no hay horarios para la próxima jornada.</p>'}
{f'<h2>Ya jugados: lo que decía el modelo</h2><div class="tw"><table>{head}{li_re}</table></div>' if li_re else ''}
<a class="cta" href="../">Ver la Liga en directo</a>"""
    title = f"Pronósticos de {'la jornada ' + str(jor) + ' de ' if jor else ''}LaLiga: probabilidades de cada partido | Simuliga"
    desc = f"Probabilidades de victoria, empate y derrota de cada partido de {'la jornada ' + str(jor) + ' de ' if jor else ''}LaLiga, con los marcadores más probables. Actualizado el {up}."
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(page(title, desc, style + body, base if base else '', img))
    for fn in os.listdir(out):  # fuera las páginas que ya no tocan (partido aplazado sin fecha, temporada anterior)
        if fn.endswith('.html') and fn != 'index.html' and fn[:-5] not in made:
            os.remove(os.path.join(out, fn))
    return made


if __name__ == '__main__':
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = json.load(open(os.path.join(root, 'site', 'data.json')))
    rows = json.load(open(os.path.join(root, 'site', 'predictions.json')))
    print(generate(d, os.path.join(root, 'site'), os.environ.get('SITE_URL', ''), rows))
