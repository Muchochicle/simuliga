"""Imágenes y textos para redes, generados tras cada actualización -> site/share/

  titulo.png, champions.png, descenso.png, jornada.png  (1080x1350, formato vertical de Instagram)
  index.json   lista de imágenes con su texto listo para publicar
  resumen.txt  resumen para newsletter o mensaje largo
"""
from __future__ import annotations
import datetime as dt, json, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, 'fonts')
for f in os.listdir(FONTS):
    if f.endswith('.ttf'):
        fm.fontManager.addfont(os.path.join(FONTS, f))
DISPLAY = fm.FontProperties(fname=os.path.join(FONTS, 'BarlowCondensed-ExtraBold.ttf'))
TEXT = fm.FontProperties(fname=os.path.join(FONTS, 'Barlow-Regular.ttf'))
SEMI = fm.FontProperties(fname=os.path.join(FONTS, 'Barlow-SemiBold.ttf'))

BAND, INK, MUT, BAR, TRACK, ACC = '#0e2a1f', '#eef4ef', '#a9c2b5', '#4fd39a', '#1d3d30', '#ff8a96'
W, H = 1080, 1350
CANAL = os.environ.get('SIMULIGA_CANAL', 't.me/simuliga')  # vacío para no mostrarlo
MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
SHORT = {'BAR': 'Barça', 'RMA': 'Madrid', 'ATM': 'Atlético'}
TEAMCOL = {'BAR': '#5a8ef0', 'RMA': '#bd9322', 'ATM': '#e8506a'}
FEM = {'RSO'}  # «la Real»; el resto de clubes van con «el»


def art(i, name):
    return ('La ' if i in FEM else 'El ') + name


def pct(p, d=1):
    lo, hi = (0.001, 0.999) if d else (0.005, 0.995)
    if p <= 0:
        return '0 %'
    if p < lo:
        return '<0,1 %' if d else '<1 %'
    if hi < p < 1:
        return '>99,9 %' if d else '>99 %'
    return f'{100 * p:.{d}f} %'.replace('.', ',')


def pp(d):
    return ('+' if d >= 0 else '−') + f'{abs(100 * d):.1f}'.replace('.', ',')


def fecha(iso):
    y, m, d = map(int, iso.split('-'))
    return f'{d} de {MESES[m - 1]} de {y}'


def canvas(head, sub, updated, note=''):
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    fig.patch.set_facecolor(BAND)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis('off')
    ax.text(64, 70, 'Simuliga', fontproperties=SEMI, fontsize=26, color=INK, va='center')
    ax.text(W - 64, 70, f'LaLiga · {fecha(updated)}', fontproperties=TEXT, fontsize=22, color=MUT, va='center', ha='right')
    th = ax.text(64, 120, head, fontproperties=DISPLAY, fontsize=58, color=INK, va='top', linespacing=1.05)
    ys = bottom(fig, th) + 18
    sh = ax.text(64, ys, sub, fontproperties=TEXT, fontsize=24, color=MUT, va='top', linespacing=1.3)
    ax.text(64, H - 50, '100.000 temporadas simuladas' if CANAL else '100.000 temporadas simuladas con un modelo de goles y goles esperados (xG).',
            fontproperties=TEXT, fontsize=19, color=MUT, va='center')
    if CANAL:  # cada imagen que se comparte lleva al canal de avisos
        ax.text(W - 64, H - 50, f'Avisos en Telegram: {CANAL}', fontproperties=SEMI, fontsize=20, color=INK, va='center', ha='right')
    if note:
        ax.text(64, H - 84, note, fontproperties=TEXT, fontsize=19, color=MUT, va='center')
    return fig, ax, bottom(fig, sh) + 48


def bottom(fig, txt):
    """Borde inferior de un texto, en píxeles desde arriba."""
    bb = txt.get_window_extent(renderer=fig.canvas.get_renderer())
    return H - bb.y0


def wrap(text, n=27):
    out, line = [], ''
    for w in text.split():
        if len(line) + len(w) + 1 > n and line:
            out.append(line); line = w
        else:
            line = (line + ' ' + w).strip()
    out.append(line)
    return '\n'.join(out)


def bars(ax, y0, rows, row_h=96, limit=H - 150):
    """rows: [(nombre, valor 0-1, texto valor, texto pequeño)]; recorta filas que no caben."""
    x0, x1 = 64, W - 64
    rows = rows[:max(1, int((limit - y0) // row_h))]
    for i, (name, v, vt, small) in enumerate(rows):
        y = y0 + i * row_h
        ax.text(x0, y, name, fontproperties=SEMI, fontsize=30, color=INK, va='center')
        ax.text(x1, y, vt, fontproperties=DISPLAY, fontsize=40, color=INK, va='center', ha='right')
        if small:
            ax.text(x1 - 190, y, small, fontproperties=TEXT, fontsize=22, color=MUT, va='center', ha='right')
        by = y + 30
        ax.add_patch(FancyBboxPatch((x0, by), x1 - x0, 12, boxstyle='round,pad=0,rounding_size=6', fc=TRACK, ec='none'))
        if v > 0:
            ax.add_patch(FancyBboxPatch((x0, by), max(12, (x1 - x0) * v), 12, boxstyle='round,pad=0,rounding_size=6', fc=BAR, ec='none'))


def save(fig, path):
    fig.savefig(path, dpi=100, facecolor=BAND)
    plt.close(fig)


def generate(data, site_dir):
    out = os.path.join(site_dir, 'share'); os.makedirs(out, exist_ok=True)
    T = data['teams']; N = data['names']; up = data['updated']
    nm = lambda i: SHORT.get(i) or N[i]
    evo = data.get('evolution') or []
    prev = evo[-2] if len(evo) >= 2 else None
    since = f" desde el {fecha(prev['date']).rsplit(' de ', 1)[0]}" if prev else ''
    note = f'En gris, cambio{since}, en puntos.' if prev else ''
    items = []

    # 1) título
    lead = sorted(T, key=lambda t: -t['title'])
    rows = [t for t in lead if t['title'] >= 0.001][:6]
    L = rows[0]
    head = wrap(f"{art(L['id'], nm(L['id']))} gana la Liga en {round(100 * L['title'])} de cada 100 temporadas")
    fig, ax, y0 = canvas(head, 'Probabilidad de ser campeón', up, note)
    bars(ax, y0 + 30, [(N[t['id']], t['title'], pct(t['title']), pp(t['title'] - prev['title'].get(t['id'], 0)) if prev else '') for t in rows], 120)
    ytop = y0 + 30 + 120 * len(rows) + 20
    if len(evo) >= 3 and H - 110 - ytop > 300:
        ax.text(64, ytop, 'Así ha cambiado durante la temporada', fontproperties=SEMI, fontsize=24, color=INK, va='top')
        gx = fig.add_axes([140 / W, 150 / H, (W - 140 - 250) / W, (H - 150 - ytop - 70) / H]); gx.set_facecolor(BAND)
        labs = []
        ds = [dt.date.fromisoformat(e['date']) for e in evo]
        for t in rows[:3]:
            col = TEAMCOL.get(t['id'], MUT); vs = [100 * e['title'].get(t['id'], 0) for e in evo]
            gx.plot(ds, vs, color=col, lw=3.2, solid_joinstyle='round')
            gx.plot(ds[-1:], vs[-1:], 'o', color=col, ms=9, mec=BAND, mew=2)
            labs.append([vs[-1], f"{nm(t['id'])} {pct(t['title'], 0)}"])
        labs.sort(key=lambda l: -l[0])
        for i in range(1, len(labs)):  # separa etiquetas que se pisan
            labs[i][0] = min(labs[i][0], labs[i - 1][0] - 9)
        for yv, txt in labs:
            gx.annotate(txt, (ds[-1], yv), xytext=(16, 0), textcoords='offset points', va='center',
                        fontproperties=SEMI, fontsize=21, color=INK, annotation_clip=False)
        gx.set_ylim(-3, 103); gx.set_yticks([0, 50, 100]); gx.set_yticklabels(['0 %', '50 %', '100 %'], fontproperties=TEXT, fontsize=18, color=MUT)
        gx.grid(axis='y', color='#ffffff', alpha=.12); gx.tick_params(length=0, colors=MUT)
        gx.set_xticks([ds[0], ds[-1]]); gx.set_xticklabels([f"{ds[0].day} {MESES[ds[0].month - 1][:3]}", f"{ds[-1].day} {MESES[ds[-1].month - 1][:3]}"], fontproperties=TEXT, fontsize=18, color=MUT)
        for sp in gx.spines.values():
            sp.set_visible(False)
    save(fig, os.path.join(out, 'titulo.png'))
    items.append(dict(file='titulo.png', title='Título', text=(
        f"{art(L['id'], nm(L['id']))} es campeón en el {pct(L['title'])} de 100.000 temporadas simuladas. "
        + ' · '.join(f"{nm(t['id'])} {pct(t['title'])}" for t in rows[1:4]) + '. #LaLiga')))

    # 2) Champions
    c = sorted([t for t in T if 0.01 <= t['top4'] < 0.995], key=lambda t: -t['top4'])[:7]
    sure = [nm(t['id']) for t in T if t['top4'] >= 0.995]
    if c:
        mid = min(c, key=lambda t: abs(t['top4'] - 0.5))
        head = wrap(f"{art(mid['id'], nm(mid['id']))} entra en Champions en el {pct(mid['top4'], 0)} de las simulaciones")
        sub = 'Probabilidad de acabar entre los cuatro primeros'
        if sure:
            sub += '\n' + (' y '.join([', '.join(sure[:-1]), sure[-1]]) if len(sure) > 1 else sure[0]) + ': más del 99,5 %'
        fig, ax, y0 = canvas(head, sub, up, note)
        bars(ax, y0 + 20, [(N[t['id']], t['top4'], pct(t['top4']), pp(t['top4'] - prev['top4'].get(t['id'], 0)) if prev and 'top4' in prev else '') for t in c], 112)
        save(fig, os.path.join(out, 'champions.png'))
        items.append(dict(file='champions.png', title='Champions', text=(
            'La pelea por la Champions: ' + ' · '.join(f"{nm(t['id'])} {pct(t['top4'], 0)}" for t in c[:5]) + '. #LaLiga')))

    # 3) descenso
    r = sorted([t for t in T if t['releg'] >= 0.02], key=lambda t: -t['releg'])[:8]
    if r:
        top = r[0]; nxt = r[1:3]
        head = wrap(f"{art(top['id'], nm(top['id']))} baja en el {pct(top['releg'], 1 if top['releg'] >= 0.95 else 0)} de las temporadas" if top['releg'] >= 0.8 else
                    f"{art(top['id'], nm(top['id']))}, el más amenazado: {pct(top['releg'], 0)} de descenso")
        sub = 'Probabilidad de acabar entre los tres últimos' + ('\nLe siguen ' + ' y '.join(f"{nm(t['id'])} ({pct(t['releg'], 0)})" for t in nxt) if nxt else '')
        fig, ax, y0 = canvas(head, sub, up, note)
        bars(ax, y0 + 20, [(N[t['id']], t['releg'], pct(t['releg']), pp(t['releg'] - prev['releg'].get(t['id'], 0)) if prev and 'releg' in prev else '') for t in r], 104)
        save(fig, os.path.join(out, 'descenso.png'))
        items.append(dict(file='descenso.png', title='Descenso', text=(
            'Así está la lucha por no bajar: ' + ' · '.join(f"{nm(t['id'])} {pct(t['releg'], 0)}" for t in r[:5]) + '. #LaLiga')))

    # 4) próxima jornada, como una quiniela
    nx = [f for f in data['fixtures'] if f.get('when')]
    if nx:
        rd = nx[0].get('round')
        fig, ax, y0 = canvas(f"Jornada {rd}, según el modelo" if rd else 'La próxima jornada', 'Probabilidad de 1, X y 2 y marcador más probable del favorito', up)
        cols = [590, 715, 840]; y = y0 + 10
        for k, lab in enumerate(['1', 'X', '2']):
            ax.text(cols[k], y, lab, fontproperties=SEMI, fontsize=24, color=MUT, ha='right', va='center')
        ax.text(W - 64, y, 'Marcador', fontproperties=SEMI, fontsize=20, color=MUT, ha='right', va='center')
        rh = min(86, (H - 140 - y) / max(1, len(nx)))
        for i, f in enumerate(nx):
            yy = y + 56 + i * rh
            ax.text(64, yy, f"{nm(f['h'])} – {nm(f['a'])}", fontproperties=SEMI, fontsize=27, color=INK, va='center')
            ax.text(64, yy + 30, f['when'], fontproperties=TEXT, fontsize=18, color=MUT, va='center')
            mx = f['p'].index(max(f['p']))
            for k, p in enumerate(f['p']):
                ax.text(cols[k], yy, f"{round(100 * p)} %", fontproperties=DISPLAY if k == mx else TEXT, fontsize=30 if k == mx else 26,
                        color=ACC if k == mx else INK, ha='right', va='center')
            ax.text(W - 64, yy, f['likely'], fontproperties=TEXT, fontsize=24, color=MUT, ha='right', va='center')
        save(fig, os.path.join(out, 'jornada.png'))
        fav = max(nx, key=lambda f: max(f['p']))
        items.append(dict(file='jornada.png', title='Jornada', text=(
            f"Jornada {rd or ''}: el favorito más claro es {(art(fav['h'], nm(fav['h'])) if fav['p'][0] > fav['p'][2] else art(fav['a'], nm(fav['a']))).lower()[:3] + (nm(fav['h']) if fav['p'][0] > fav['p'][2] else nm(fav['a']))} "
            f"({round(100 * max(fav['p']))} %) en el {nm(fav['h'])} – {nm(fav['a'])}. ¿Qué partido puede dar la sorpresa? #LaLiga")))

    # resumen largo
    lines = [f"Simuliga · LaLiga a {fecha(up)}", '',
             f"Título: " + ', '.join(f"{N[t['id']]} {pct(t['title'])}" for t in lead[:3]) + '.']
    if c:
        lines.append('Champions: ' + ', '.join(f"{N[t['id']]} {pct(t['top4'], 0)}" for t in c[:5]) + '.')
    if r:
        lines.append('Descenso: ' + ', '.join(f"{N[t['id']]} {pct(t['releg'], 0)}" for t in r[:5]) + '.')
    ch = data.get('changes')
    if ch and ch.get('deltas'):
        mt = {'title': 'título', 'top4': 'top 4', 'releg': 'descenso'}
        lines += ['', 'Lo que más se ha movido: ' + '; '.join(f"{N[x['team']]} ({mt[x['metric']]}) {pct(x['before'], 0)} → {pct(x['after'], 0)}" for x in ch['deltas'][:4]) + '.']
    st = data.get('stakes') or []
    if st:
        big = max(st, key=lambda s: max((k['swing'] for k in s['key']), default=0))
        k = big['key'][0]; mt = {'title': 'ser campeón', 'top4': 'entrar en Champions', 'releg': 'bajar'}
        lines += ['', f"El partido con más en juego: {N[big['h']]} – {N[big['a']]}. Las opciones de {N[k['team']]} de {mt[k['metric']]} "
                      f"van del {pct(min(k['v']), 0)} al {pct(max(k['v']), 0)} según el resultado."]
    json.dump(dict(updated=up, generated=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), items=items),
              open(os.path.join(out, 'index.json'), 'w'), ensure_ascii=False)
    open(os.path.join(out, 'resumen.txt'), 'w').write('\n'.join(lines) + '\n')
    return items


if __name__ == '__main__':
    root = os.path.dirname(HERE)
    d = json.load(open(os.path.join(root, 'site', 'data.json')))
    for it in generate(d, os.path.join(root, 'site')):
        print(it['file'], '·', it['text'])
