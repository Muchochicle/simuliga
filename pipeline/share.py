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
from matplotlib.textpath import TextPath

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, 'fonts')
for f in os.listdir(FONTS):
    if f.endswith('.ttf'):
        fm.fontManager.addfont(os.path.join(FONTS, f))
_f = lambda n: fm.FontProperties(fname=os.path.join(FONTS, n))
BLACK, XBOLD, TEXT, SEMI = _f('Archivo-Black.ttf'), _f('Archivo-ExtraBold.ttf'), _f('Inter-Regular.ttf'), _f('Inter-SemiBold.ttf')
DISPLAY = XBOLD

# Marca: azul marino y amarillo; un color por pregunta (campeón azul, Champions verde, descenso naranja)
BAND, INK, MUT, TRACK, RULE, BRAND = '#0A1B3D', '#FFFFFF', '#B9C4DD', '#13285A', '#2A3D6B', '#FFD23F'
MT, M4, MR = '#257DE0', '#00B894', '#F47230'
BAR, ACC = MT, BRAND
W, H, PAD = 1080, 1350, 76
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


def pt(px):
    """Tamaño de letra en puntos para una altura en píxeles (las imágenes se guardan a 100 ppp)."""
    return px * 0.72


def width(text, fp, px):
    return TextPath((0, 0), text, prop=fp, size=px).get_extents().width if text.strip() else 0


def lines(text, fp, px, maxw):
    """Parte un texto en líneas que caben en maxw píxeles."""
    out, line = [], ''
    for w in text.split():
        t = (line + ' ' + w).strip()
        if line and width(t, fp, px) > maxw:
            out.append(line); line = w
        else:
            line = t
    out.append(line)
    if len(out) == 2:  # dos líneas equilibradas, sin una palabra sola abajo
        ws = text.split()
        best = min(range(1, len(ws)), key=lambda k: max(width(' '.join(ws[:k]), fp, px), width(' '.join(ws[k:]), fp, px)))
        a, b = ' '.join(ws[:best]), ' '.join(ws[best:])
        if max(width(a, fp, px), width(b, fp, px)) <= maxw:
            out = [a, b]
    return out


def block(ax, y, text, fp, px, color, lh, maxw=W - 2 * PAD):
    """Escribe un párrafo desde y (borde superior) y devuelve dónde acaba."""
    for i, ln in enumerate(lines(text, fp, px, maxw)):
        ax.text(PAD, y + i * lh + lh / 2, ln, fontproperties=fp, fontsize=pt(px), color=color, va='center_baseline')
    return y + lh * len(lines(text, fp, px, maxw))


def logo(ax, x, y, size):
    k = size / 26
    for rx, ry, rh in ((1, 15, 10), (10, 8, 17), (19, 1, 24)):
        ax.add_patch(FancyBboxPatch((x + rx * k, y + ry * k), 6 * k, rh * k, boxstyle=f'round,pad=0,rounding_size={1.5 * k}', fc=BRAND, ec='none'))


def canvas(kicker, color, title, sub, updated, caption, note=''):
    """Lienzo común: marca, pregunta, frase con el dato y pie con simuliga.es. Devuelve dónde empieza el contenido."""
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    fig.patch.set_facecolor(BAND)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis('off')
    logo(ax, PAD, 72, 44)
    ax.text(PAD + 58, 94, 'simuliga', fontproperties=BLACK, fontsize=pt(42), color=INK, va='center_baseline')
    ax.text(W - PAD, 94, f'LaLiga · {fecha(updated).rsplit(" de ", 1)[0]}', fontproperties=TEXT, fontsize=pt(26), color=MUT, va='center_baseline', ha='right')
    ax.add_patch(FancyBboxPatch((PAD, 165), 22, 22, boxstyle='round,pad=0,rounding_size=6', fc=color, ec='none'))
    ax.text(PAD + 36, 176, kicker, fontproperties=SEMI, fontsize=pt(28), color=MUT, va='center_baseline')
    y = block(ax, 206, title, BLACK, 92, INK, 94)
    y = block(ax, y + 18, sub, TEXT, 30, MUT, 42) if sub else y
    # pie: línea, explicación y la dirección de la web en amarillo
    ax.plot([PAD, W - PAD], [H - 168, H - 168], color=RULE, lw=2, solid_capstyle='butt')
    pill = 'simuliga.es'; pw = width(pill, XBOLD, 30) + 44
    ax.add_patch(FancyBboxPatch((W - PAD - pw, H - 72 - 60), pw, 60, boxstyle='round,pad=0,rounding_size=30', fc=BRAND, ec='none'))
    ax.text(W - PAD - pw / 2, H - 72 - 30, pill, fontproperties=XBOLD, fontsize=pt(30), color=BAND, va='center_baseline', ha='center')
    # cada imagen que se comparte lleva también al canal de avisos
    foot = [caption, '100.000 temporadas simuladas' + (f' · Avisos: {CANAL}' if CANAL else '')]
    for i, t in enumerate(reversed(foot)):
        ax.text(PAD, H - 72 - 16 - i * 34, t, fontproperties=TEXT, fontsize=pt(23), color=MUT, va='baseline')
    if note:
        ax.text(W - PAD, H - 196, note, fontproperties=TEXT, fontsize=pt(21), color=MUT, va='baseline', ha='right')
    return fig, ax, y + 44


def bars(ax, y0, rows, row_h=100, limit=H - 230, color=BAR):
    """rows: [(nombre, valor 0-1, texto valor, texto pequeño)]; recorta filas que no caben."""
    rows = rows[:max(1, int((limit - y0) // row_h))]
    namew = min(380, max(250, max(width(r[0], XBOLD, 44) for r in rows) + 28))
    x0, x1 = PAD + namew, W - PAD - 200
    for i, (name, v, vt, small) in enumerate(rows):
        y = y0 + i * row_h + row_h / 2
        ax.text(PAD, y, name, fontproperties=XBOLD, fontsize=pt(44), color=INK, va='center_baseline')
        ax.text(W - PAD, y, vt, fontproperties=XBOLD, fontsize=pt(44), color=INK, va='center_baseline', ha='right')
        if small:
            ax.text(W - PAD, y + 36, small, fontproperties=TEXT, fontsize=pt(21), color=MUT, va='center_baseline', ha='right')
        ax.add_patch(FancyBboxPatch((x0, y - 13), x1 - x0, 26, boxstyle='round,pad=0,rounding_size=13', fc=TRACK, ec='none'))
        if v > 0:
            ax.add_patch(FancyBboxPatch((x0, y - 13), max(26, (x1 - x0) * v), 26, boxstyle='round,pad=0,rounding_size=13', fc=color, ec='none'))
    return y0 + row_h * len(rows)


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
    note = f'Debajo de cada cifra, cambio{since} en puntos' if prev else ''
    items = []

    # 1) título
    lead = sorted(T, key=lambda t: -t['title'])
    rows = [t for t in lead if t['title'] >= 0.001][:6]
    L = rows[0]
    sub = f"{art(L['id'], nm(L['id']))} gana la Liga en {round(100 * L['title'])} de cada 100 temporadas simuladas."
    fig, ax, y0 = canvas('Título', MT, '¿Quién gana la Liga?', sub, up, 'Probabilidad de ser campeón', note)
    ytop = bars(ax, y0, [(N[t['id']], t['title'], pct(t['title']), pp(t['title'] - prev['title'].get(t['id'], 0)) if prev else '') for t in rows], 100, color=MT) + 34
    gbot = H - 250
    if len(evo) >= 3 and gbot - ytop > 230:
        ax.text(PAD, ytop + 14, 'Así ha cambiado durante la temporada', fontproperties=SEMI, fontsize=pt(24), color=INK, va='center_baseline')
        gtop = ytop + 64
        gx = fig.add_axes([150 / W, (H - gbot) / H, (W - 150 - 260) / W, (gbot - gtop) / H]); gx.set_facecolor(BAND)
        labs = []
        ds = [dt.date.fromisoformat(e['date']) for e in evo]
        for t in rows[:3]:
            col = TEAMCOL.get(t['id'], MUT); vs = [100 * e['title'].get(t['id'], 0) for e in evo]
            gx.plot(ds, vs, color=col, lw=3.2, solid_joinstyle='round')
            gx.plot(ds[-1:], vs[-1:], 'o', color=col, ms=9, mec=BAND, mew=2)
            labs.append([vs[-1], f"{nm(t['id'])} {pct(t['title'], 0)}"])
        labs.sort(key=lambda l: -l[0])
        labs[-1][0] = max(labs[-1][0], 10)  # separa etiquetas que se pisan, sin bajar hasta las fechas
        for i in range(len(labs) - 2, -1, -1):
            labs[i][0] = max(labs[i][0], labs[i + 1][0] + 15)
        for yv, txt in labs:
            gx.annotate(txt, (ds[-1], yv), xytext=(16, 0), textcoords='offset points', va='center',
                        fontproperties=SEMI, fontsize=pt(24), color=INK, annotation_clip=False)
        gx.set_ylim(-3, 103); gx.set_yticks([0, 50, 100]); gx.set_yticklabels(['0 %', '50 %', '100 %'], fontproperties=TEXT, fontsize=pt(21), color=MUT)
        gx.grid(axis='y', color=RULE, lw=1.5); gx.tick_params(length=0, colors=MUT); gx.set_axisbelow(True)
        gx.set_xticks([ds[0], ds[-1]]); gx.set_xticklabels([f"{ds[0].day} {MESES[ds[0].month - 1][:3]}", f"{ds[-1].day} {MESES[ds[-1].month - 1][:3]}"], fontproperties=TEXT, fontsize=pt(21), color=MUT)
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
        sub = f"{art(mid['id'], nm(mid['id']))} entra en el {pct(mid['top4'], 0)} de las simulaciones."
        if sure:
            sub += ' ' + (' y '.join([', '.join(sure[:-1]), sure[-1]]) if len(sure) > 1 else sure[0]) + ', más del 99,5 %.'
        fig, ax, y0 = canvas('Champions', M4, '¿Quién va a la Champions?', sub, up, 'Probabilidad de acabar entre los cuatro primeros', note)
        bars(ax, y0, [(N[t['id']], t['top4'], pct(t['top4']), pp(t['top4'] - prev['top4'].get(t['id'], 0)) if prev and 'top4' in prev else '') for t in c], 100, color=M4)
        save(fig, os.path.join(out, 'champions.png'))
        items.append(dict(file='champions.png', title='Champions', text=(
            'La pelea por la Champions: ' + ' · '.join(f"{nm(t['id'])} {pct(t['top4'], 0)}" for t in c[:5]) + '. #LaLiga')))

    # 3) descenso
    r = sorted([t for t in T if t['releg'] >= 0.02], key=lambda t: -t['releg'])[:8]
    if r:
        top = r[0]; nxt = r[1:3]
        sub = (f"{art(top['id'], nm(top['id']))} baja en el {pct(top['releg'], 1 if top['releg'] >= 0.95 else 0)} de las temporadas." if top['releg'] >= 0.8 else
               f"{art(top['id'], nm(top['id']))}, el más amenazado: {pct(top['releg'], 0)} de descenso.")
        if nxt:
            sub += ' Le siguen ' + ' y '.join(f"{nm(t['id'])} ({pct(t['releg'], 0)})" for t in nxt) + '.'
        fig, ax, y0 = canvas('Descenso', MR, '¿Quién baja a Segunda?', sub, up, 'Probabilidad de acabar entre los tres últimos', note)
        bars(ax, y0, [(N[t['id']], t['releg'], pct(t['releg']), pp(t['releg'] - prev['releg'].get(t['id'], 0)) if prev and 'releg' in prev else '') for t in r], 100, color=MR)
        save(fig, os.path.join(out, 'descenso.png'))
        items.append(dict(file='descenso.png', title='Descenso', text=(
            'Así está la lucha por no bajar: ' + ' · '.join(f"{nm(t['id'])} {pct(t['releg'], 0)}" for t in r[:5]) + '. #LaLiga')))

    # 4) próxima jornada, como una quiniela
    nx = [f for f in data['fixtures'] if f.get('when')]
    if nx:
        rd = nx[0].get('round')
        fig, ax, y0 = canvas('La jornada', BRAND, f'La jornada {rd}' if rd else 'La próxima jornada',
                             'Probabilidad de 1, X y 2 y marcador más probable del favorito.', up, 'Antes de cada partido')
        cols = [600, 725, 850]; y = y0 - 6
        for k, lab in enumerate(['1', 'X', '2']):
            ax.text(cols[k], y, lab, fontproperties=SEMI, fontsize=pt(24), color=MUT, ha='right', va='center_baseline')
        ax.text(W - PAD, y, 'Marcador', fontproperties=SEMI, fontsize=pt(20), color=MUT, ha='right', va='center_baseline')
        ax.plot([PAD, W - PAD], [y + 24, y + 24], color=RULE, lw=1.5)
        rh = min(98, (H - 240 - (y + 30)) / max(1, len(nx)))
        big = rh >= 70
        for i, f in enumerate(nx):
            yy = y + 30 + i * rh + rh / 2 - (10 if big else 0)
            ax.text(PAD, yy, f"{nm(f['h'])} – {nm(f['a'])}", fontproperties=XBOLD, fontsize=pt(30 if big else 26), color=INK, va='center_baseline')
            if big:
                ax.text(PAD, yy + 28, f['when'], fontproperties=TEXT, fontsize=pt(19), color=MUT, va='center_baseline')
            mx = f['p'].index(max(f['p']))
            for k, p in enumerate(f['p']):
                ax.text(cols[k], yy, f"{round(100 * p)} %", fontproperties=XBOLD if k == mx else TEXT, fontsize=pt(32 if k == mx else 27),
                        color=ACC if k == mx else INK, ha='right', va='center_baseline')
            ax.text(W - PAD, yy, f['likely'], fontproperties=SEMI, fontsize=pt(26), color=MUT, ha='right', va='center_baseline')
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
