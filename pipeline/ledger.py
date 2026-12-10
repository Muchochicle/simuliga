"""Registro público de pronósticos de esta temporada -> site/predictions.json

- Antes de cada partido se guarda la probabilidad 1X2 del modelo (se va actualizando hasta el inicio).
- Al terminar, se apunta el resultado y se puntúa.
- `--backfill` reconstruye los partidos ya jugados reajustando el modelo cada semana SOLO con los
  datos anteriores (se marcan como «reconstruida» para ser transparentes).
Uso: python pipeline/ledger.py --backfill --source local
"""
from __future__ import annotations
import argparse, datetime as dt, json, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import DixonColes, days
import sources

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, 'site', 'predictions.json')


def outcome(hg, ag):
    return 0 if hg > ag else 1 if hg == ag else 2


def rps(p, o):
    c = np.cumsum(p); e = np.cumsum(np.eye(3)[o])
    return float(((c - e)[:2] ** 2).sum() / 2)


def load():
    return json.load(open(PATH)) if os.path.exists(PATH) else []


def save(rows):
    rows.sort(key=lambda r: (r.get('utc') or r['date'] or '', r['h']))
    json.dump(rows, open(PATH, 'w'), ensure_ascii=False, separators=(',', ':'))


def summary(rows, names, market=None):
    """Resumen para la web: aciertos, error frente a referencia y casas, últimos partidos y sorpresas."""
    done = [r for r in rows if r.get('result')]
    if not done:
        return None
    P = np.array([r['p'] for r in done]); Y = np.array([outcome(*r['result']) for r in done])
    base = np.array([0.45, 0.26, 0.29])  # reparto medio de LaLiga (local, empate, visitante)
    fav = float(np.mean(P.argmax(1) == Y))
    out = dict(n=len(done), fav_hit=fav, rps=float(np.mean([rps(p, o) for p, o in zip(P, Y)])),
               rps_base=float(np.mean([rps(base, o) for o in Y])),
               n_previa=sum(1 for r in done if r['src'] == 'previa'))
    mk = [(r, r['odds']) for r in done if r.get('odds')]
    if mk:
        mp = [(1 / np.array(o)) / (1 / np.array(o)).sum() for _, o in mk]
        out['market'] = dict(n=len(mk), rps=float(np.mean([rps(p, outcome(*r['result'])) for (r, _), p in zip(mk, mp)])),
                             rps_model=float(np.mean([rps(np.array(r['p']), outcome(*r['result'])) for r, _ in mk])))
    last = sorted(done, key=lambda r: (r.get('utc') or r['date'] or ''), reverse=True)[:12]
    out['last'] = [dict(h=r['h'], a=r['a'], date=r['date'], p=r['p'], result=r['result'], src=r['src']) for r in last]
    sur = sorted(done, key=lambda r: r['p'][outcome(*r['result'])])[:5]
    out['surprises'] = [dict(h=r['h'], a=r['a'], date=r['date'], p=r['p'], result=r['result']) for r in sur]
    return out


def backfill(source='local', step=7):
    from build import PAST, HALF_LIFE, RIDGE, XG_WEIGHT, SEASON, tid
    played, pending, _ = sources.current_season_local() if source == 'local' else (None, None, None)
    if played is None:
        token = os.environ.get('FOOTBALL_DATA_TOKEN') or sys.exit('Falta FOOTBALL_DATA_TOKEN')
        from build import SEASON_YEAR
        played, pending, _ = sources.current_season_api(SEASON_YEAR, token)
    xg = sources.current_xg(SEASON, refresh=source != 'local')
    odds = {}
    try:  # cuotas de cierre de la temporada actual (para comparar con el mercado), si las hay
        for m in sources.load_fd_csv(sources._xg_file(SEASON, source != 'local'), SEASON):
            if m.get('odds'):
                odds[(m['home'], m['away'])] = m['odds']
    except Exception as e:
        print('Aviso: sin cuotas de esta temporada:', e)
    for m in played:
        m['hxg'], m['axg'] = xg.get((m['home'], m['away']), (None, None))
    hist = sources.history_xg(PAST)
    cur = [dict(season=SEASON, **{k: m.get(k) for k in ('date', 'home', 'away', 'hg', 'ag', 'hxg', 'axg')}) for m in played]
    start = min(m['date'] for m in played)
    rows = []
    t = days(start); tmax = max(days(m['date']) for m in played)
    while t <= tmax:
        wk = [m for m in played if t <= days(m['date']) < t + step]
        if wk:
            as_of = dt.date.fromordinal(t).isoformat()
            model = DixonColes(HALF_LIFE, RIDGE, xg_weight=XG_WEIGHT).fit(hist + cur, as_of, start)
            for m in wk:
                p = [round(v, 4) for v in model.probs_1x2(m['home'], m['away'])]
                r = dict(h=tid(m['home']), a=tid(m['away']), date=m['date'], utc=m.get('utc'), p=p, src='reconstruida', result=[m['hg'], m['ag']])
                if (m['home'], m['away']) in odds:
                    r['odds'] = odds[(m['home'], m['away'])]
                rows.append(r)
        t += step
    return rows


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--backfill', action='store_true')
    ap.add_argument('--source', choices=['api', 'local'], default='local')
    args = ap.parse_args()
    if args.backfill:
        old = {(r['h'], r['a']): r for r in load() if r['src'] == 'previa'}
        rows = backfill(args.source)
        rows = [old.get((r['h'], r['a']), r) for r in rows] + [r for k, r in old.items() if k not in {(x['h'], x['a']) for x in rows}]
        save(rows)
        names = json.load(open(os.path.join(ROOT, 'site', 'data.json')))['names']
        s = summary(rows, names)
        print(f"{s['n']} partidos · favorito acertado {100 * s['fav_hit']:.1f} % · RPS {s['rps']:.4f} (referencia {s['rps_base']:.4f})"
              + (f" · con cuotas ({s['market']['n']}): modelo {s['market']['rps_model']:.4f} vs casas {s['market']['rps']:.4f}" if 'market' in s else ''))
        for x in s['surprises']:
            print('sorpresa:', x)
